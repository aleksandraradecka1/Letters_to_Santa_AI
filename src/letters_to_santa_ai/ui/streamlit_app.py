"""Render the Letters to Santa AI flow as a Streamlit application."""

import logging
import time
from collections.abc import Callable, Sequence
from html import escape

import streamlit as st
from streamlit_folium import st_folium

from letters_to_santa_ai.schemas import GeoCoord, LetterDraft
from letters_to_santa_ai.services.demo_catalog import DemoUnavailable
from letters_to_santa_ai.services.demo_runner import DemoRunner
from letters_to_santa_ai.ui.presenter import UiPresenter
from letters_to_santa_ai.ui.route_map import RouteMapBuilder
from letters_to_santa_ai.ui.runtime import UiServices
from letters_to_santa_ai.ui.views import (
    ComposeView,
    HighlightRole,
    ProductRowView,
    ResultView,
    RouteView,
    ShoppingView,
    WishCardView,
)
from letters_to_santa_ai.workflow.assemble import SubmissionResult

LOGGER = logging.getLogger(__name__)


class SantaApp:
    """Drive one visitor from the landing hero to the workshop finale."""

    def __init__(
        self,
        services: UiServices,
        presenter: UiPresenter,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        """Store the services, the presenter and the pacing function."""
        self._services = services
        self._presenter = presenter
        self._sleeper = sleeper if sleeper is not None else time.sleep
        self._map_builder = RouteMapBuilder(services.config)

    def run(self) -> None:
        """Configure the page and render the stage the visitor is on."""
        ui = self._services.config.ui
        st.set_page_config(page_title=ui.title, page_icon=ui.santa_mark)
        st.markdown(f"<style>{ui.theme_css}</style>", unsafe_allow_html=True)
        if "stage" not in st.session_state:
            st.session_state["stage"] = "landing"
        self._ensure_base()
        stage = st.session_state["stage"]
        if stage == "landing":
            self._render_landing()
        elif stage in ("compose", "compose-batch"):
            self._render_compose(stage)
        elif stage == "demo":
            self._render_demo_picker()
        elif stage == "reading":
            self._render_reading()
        else:
            self._render_result()
        self._render_footer()

    def _render_landing(self) -> None:
        """Render the hero with the three starting choices as wood buttons."""
        view = self._presenter.landing()
        ui = self._services.config.ui
        st.markdown(f"<style>{ui.landing_choice_css}</style>", unsafe_allow_html=True)
        st.markdown(
            "<div class='hero'>"
            f"<div class='santa'>{view.santa_mark}</div>"
            f"<h1>{view.title}</h1>"
            f"<p class='cta'>{view.tagline}</p>"
            f"<p class='sub'>{view.subtitle}</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        columns = st.columns(len(view.choices))
        for column, choice in zip(columns, view.choices, strict=True):
            with column:
                label = f"{choice.label}\n{choice.detail}"
                if st.button(
                    label, key=f"choice-{choice.key}", use_container_width=True
                ):
                    self._start(choice.key)

    def _render_footer(self) -> None:
        """Render the greyed privacy and commission footer on every stage."""
        ui = self._services.config.ui
        st.markdown(
            "<div class='footer'>"
            f"<p>{ui.privacy_notice}</p>"
            f"<p>{ui.commission_note}</p>"
            "</div>",
            unsafe_allow_html=True,
        )

    def _render_compose(self, stage: str) -> None:
        """Render the letter-writing screen for single or batch mode."""
        view = self._presenter.compose("batch" if stage == "compose-batch" else "single")
        st.markdown(f"<h2>{view.heading}</h2>", unsafe_allow_html=True)
        st.caption(view.hint)
        self._render_base_search()
        drafts = self._batch_drafts(view) if view.mode == "batch" else self._single_drafts(view)
        if drafts is not None:
            self._submit(drafts)
        self._render_start_over()

    def _render_base_search(self) -> None:
        """Render the search box that moves Santa's base of operations."""
        ui = self._services.config.ui
        st.markdown(f"<h3>{ui.base_heading}</h3>", unsafe_allow_html=True)
        query = st.text_input(ui.base_input_label, key="base-query")
        if st.button(ui.base_button, key="set-base"):
            self._set_base(query)
        st.caption(f"{ui.route_base_prefix}{st.session_state['base-name']}")
        st.caption(ui.base_hint)
        notice = st.session_state.get("base-notice")
        if notice is not None:
            st.warning(notice)

    def _set_base(self, query: str) -> None:
        """Resolve a searched base, keeping the previous one when it fails."""
        resolution = self._services.base_resolver.resolve(
            query, st.session_state["base"]
        )
        st.session_state["base"] = resolution.base
        st.session_state["base-notice"] = resolution.notice
        if resolution.notice is None and query.strip():
            st.session_state["base-name"] = query.strip()

    def _ensure_base(self) -> None:
        """Give the visit a base of operations to start from."""
        if "base" not in st.session_state:
            self._use_default_base()

    def _use_default_base(self) -> None:
        """Reset the base of operations to the configured default of Rovaniemi."""
        default = self._services.config.routing.default_base
        st.session_state["base"] = GeoCoord(
            latitude=default.latitude, longitude=default.longitude
        )
        st.session_state["base-name"] = default.name
        st.session_state["base-notice"] = None

    def _single_drafts(self, view: ComposeView) -> Sequence[LetterDraft] | None:
        """Render the write and photo tabs of a single letter and its send button."""
        formats = tuple(name.lower() for name in self._services.config.safety.image_formats)
        write_tab, photo_tab = st.tabs([view.tab_write, view.tab_photo])
        with write_tab:
            text = st.text_area(view.letter_placeholder, key="single-text")
        with photo_tab:
            upload = st.file_uploader(
                view.photo_prompt, type=list(formats), key="single-photo"
            )
            st.caption(view.photo_browse)
        if not st.button(view.send_button, key="send-single"):
            return None
        images = (upload.getvalue(),) if upload is not None else ()
        return (LetterDraft(text=text, images=images),)

    def _batch_drafts(self, view: ComposeView) -> Sequence[LetterDraft] | None:
        """Render one field per child with an add-letter control and its send button."""
        if "batch-count" not in st.session_state:
            st.session_state["batch-count"] = 1
        count = st.session_state["batch-count"]
        drafts: list[LetterDraft] = []
        for index in range(count):
            st.markdown(f"<p class='from'>{view.from_label}</p>", unsafe_allow_html=True)
            text = st.text_area(
                view.letter_placeholder, key=f"batch-text-{index}", label_visibility="collapsed"
            )
            drafts.append(LetterDraft(text=text))
        if st.button(view.add_letter, key="add-letter"):
            st.session_state["batch-count"] = count + 1
            st.rerun()
        if not st.button(view.send_button, key="send-batch"):
            return None
        return tuple(draft for draft in drafts if draft.text.strip())

    def _render_demo_picker(self) -> None:
        """Render the demo envelopes by theme name in a centred three-over-two grid."""
        view = self._presenter.demo_picker()
        st.markdown(f"<h2>{view.heading}</h2>", unsafe_allow_html=True)
        st.caption(view.hint)
        top_row, bottom_row = view.choices[:3], view.choices[3:]
        for row, centered in ((top_row, False), (bottom_row, True)):
            if not row:
                continue
            if centered:
                spacers = [0.5, *([1] * len(row)), 0.5]
                columns = st.columns(spacers)[1 : 1 + len(row)]
            else:
                columns = st.columns(len(row))
            for column, choice in zip(columns, row, strict=True):
                with column:
                    if st.button(choice.name, key=f"demo-{choice.id}"):
                        self._run_demo(choice.id)
        self._render_start_over()

    def _render_reading(self) -> None:
        """Animate Santa reading the submission, then reveal the result."""
        plan = self._presenter.reading_plan(self._result())
        placeholder = st.empty()
        for index, _step in enumerate(plan.steps):
            lines = [f"**{plan.heading}**"] + [
                f"- {step}" for step in plan.steps[: index + 1]
            ]
            with placeholder.container():
                st.markdown("\n".join(lines))
                st.progress((index + 1) / len(plan.steps))
            self._sleeper(plan.delay_seconds)
        placeholder.empty()
        st.session_state["stage"] = "result"
        st.rerun()

    def _render_result(self) -> None:
        """Render every revealed section of the submission result."""
        view = self._presenter.result_view(
            self._result(), base_name=st.session_state["base-name"]
        )
        ui = self._services.config.ui
        for banner in view.banners:
            st.warning(banner)
        self._render_stamp(view)
        self._render_magic(view)
        self._render_wishes(view)
        if view.shopping is not None:
            self._render_shopping(view.shopping)
        if view.route is not None:
            self._render_route(view.route)
        if view.no_address_notice is not None:
            st.markdown(
                f"<div class='nomap'>🧭 {view.no_address_notice}</div>",
                unsafe_allow_html=True,
            )
        if view.finale_heading is not None:
            st.markdown(
                "<div class='finale'>"
                f"{ui.elf_svg}"
                f"<h2>{view.finale_heading}</h2>"
                f"<p>{view.finale_copy}</p></div>",
                unsafe_allow_html=True,
            )
        self._render_try_again(view)
        self._render_start_over()

    def _render_stamp(self, view: ResultView) -> None:
        """Render the not-a-letter stamp when it is present."""
        if view.stamp is None:
            return
        st.markdown(f"<div class='stamp'>{view.stamp}</div>", unsafe_allow_html=True)
        st.markdown(f"<p>{view.stamp_reason}</p>", unsafe_allow_html=True)

    def _render_magic(self, view: ResultView) -> None:
        """Render the warm magic card when it is present."""
        if view.magic_heading is None:
            return
        st.markdown(
            "<div class='magic'>"
            f"<h2>{view.magic_heading}</h2>"
            f"<p>{view.magic_copy}</p>"
            f"<blockquote>{view.magic_quote}</blockquote>"
            "</div>",
            unsafe_allow_html=True,
        )

    def _render_wishes(self, view: ResultView) -> None:
        """Render the letter cards when the submission carries any wishes."""
        if not view.wish_cards:
            return
        st.markdown(f"<h2>{view.letter_heading}</h2>", unsafe_allow_html=True)
        st.caption(view.letter_hint)
        st.markdown(
            "<div class='cards'>"
            + "".join(self._wish_card_html(card) for card in view.wish_cards)
            + "</div>",
            unsafe_allow_html=True,
        )

    def _wish_card_html(self, card: WishCardView) -> str:
        """Render one letter as a paper card with its highlights or its photo."""
        ui = self._services.config.ui
        backgrounds = {
            HighlightRole.NAME: ui.highlight_name_background,
            HighlightRole.ADDRESS: ui.highlight_address_background,
            HighlightRole.WISH: ui.highlight_wish_background,
        }
        body = "".join(
            (
                ui.highlight_span_html.format(
                    background=backgrounds[segment.role], text=escape(segment.text)
                )
                if segment.role in backgrounds
                else escape(segment.text)
            )
            for segment in card.segments
        )
        if card.photo is not None:
            body = ui.wish_photo_html.format(
                src=card.photo, alt=escape(ui.wish_photo_alt)
            )
        cap = (
            f"<p class='cap'>{escape(card.toy_cap_notice)}</p>"
            if card.toy_cap_notice is not None
            else ""
        )
        return f"<div class='wishcard'>{body}{cap}</div>"

    def _render_shopping(self, view: ShoppingView) -> None:
        """Render the shopping list grouped by child from the catalogue or the shelf."""
        st.markdown(f"<h2>{view.heading}</h2>", unsafe_allow_html=True)
        st.caption(view.hint)
        st.markdown("<div class='belt'></div>", unsafe_allow_html=True)
        if not view.available:
            if view.notice is not None:
                st.warning(view.notice)
            st.markdown(
                f"<div class='badge'>{view.shelf_badge}</div>", unsafe_allow_html=True
            )
            st.markdown(f"<p>{view.shelf_explanation}</p>", unsafe_allow_html=True)
            for group in view.groups:
                if not group.shelf_names:
                    continue
                self._render_group_heading(view.grouped, group.child_name)
                for name in group.shelf_names:
                    st.markdown(
                        f"<div class='prod'>{escape(name)}</div>",
                        unsafe_allow_html=True,
                    )
            return
        for group in view.groups:
            if not group.rows:
                continue
            self._render_group_heading(view.grouped, group.child_name)
            for row in group.rows:
                self._render_product(row)
        st.caption(view.disclosure)

    def _render_group_heading(self, grouped: bool, child_name: str) -> None:
        """Render a child's name as a section heading when the list is grouped."""
        if grouped:
            st.markdown(f"<h3>For {escape(child_name)}</h3>", unsafe_allow_html=True)

    def _render_product(self, row: ProductRowView) -> None:
        """Render one matched product with its image, price and buy link."""
        ui = self._services.config.ui
        image_column, info_column, buy_column = st.columns([1, 4, 2])
        source = self._product_image_source(row.image)
        with image_column:
            if source is not None:
                st.image(source, width=ui.product_image_width)
        with info_column:
            st.markdown(
                f"<div class='prod'><strong>{escape(row.title)}</strong></div>",
                unsafe_allow_html=True,
            )
            details = [row.price, row.compare_at_price, row.domain]
            st.markdown(
                " · ".join(part for part in details if part), unsafe_allow_html=True
            )
        with buy_column:
            if row.buy_url is not None:
                st.link_button(row.view_label, row.buy_url)

    def _product_image_source(self, image: str | None) -> str | None:
        """Resolve a product image to a local demo file or its remote URL."""
        if image is None:
            return None
        local = (st.session_state.get("demo-images") or {}).get(image)
        return str(local) if local is not None else image

    def _render_route(self, view: RouteView) -> None:
        """Render the route section with its map and ordered list of stops."""
        st.markdown(f"<h2>{view.heading}</h2>", unsafe_allow_html=True)
        st.markdown(f"<div class='badge'>{view.mode_label}</div>", unsafe_allow_html=True)
        st.caption(view.base_label)
        st.markdown(f"<div class='nomap'>{view.note}</div>", unsafe_allow_html=True)
        st.markdown(" → ".join(escape(stop) for stop in view.stops), unsafe_allow_html=True)
        if view.fallback_notice is not None:
            st.info(view.fallback_notice)
        self._render_map(view)

    def _render_map(self, view: RouteView) -> None:
        """Draw Santa's animated route map, keeping the stop list if it fails."""
        ui = self._services.config.ui
        try:
            st_folium(
                self._map_builder.build(view),
                height=ui.route_map_height,
                width=ui.route_map_width,
                returned_objects=[],
            )
        except Exception:
            LOGGER.exception("Could not draw Santa's map.")
            st.info(view.map_unavailable)

    def _render_try_again(self, view: ResultView) -> None:
        """Render the try-again control that resets the session after a stamp."""
        if view.try_again is None:
            return
        if st.button(view.try_again, key="try-again"):
            self._reset_visit()

    def _render_start_over(self) -> None:
        """Render the control that clears the visit and returns to the landing hero."""
        if st.button(self._services.config.ui.start_over, key="start-over"):
            self._reset_visit()

    def _reset_visit(self) -> None:
        """Clear the whole visit and redraw the app from the landing hero."""
        st.session_state.clear()
        st.rerun()

    def _start(self, key: str) -> None:
        """Switch to the stage that the chosen landing option opens."""
        stages = {"single": "compose", "batch": "compose-batch", "demo": "demo"}
        st.session_state["stage"] = stages[key]
        st.rerun()

    def _submit(self, drafts: Sequence[LetterDraft]) -> None:
        """Run live letters through the service and move on to the reading."""
        st.session_state["demo-images"] = {}
        self._store(self._services.service.process(drafts, st.session_state["base"]))

    def _run_demo(self, demo_id: str) -> None:
        """Run a committed demo with no live calls and move on to the reading."""
        try:
            artifacts = self._services.demos.load(demo_id)
        except DemoUnavailable as error:
            LOGGER.warning("Demo %s is unavailable: %s", demo_id, error.detail)
            st.warning(error.notice)
            return
        self._use_default_base()
        st.session_state["demo-images"] = artifacts.images
        self._store(DemoRunner(self._services.config, artifacts).run())

    def _store(self, result: SubmissionResult) -> None:
        """Keep the finished result and move on to the reading stage."""
        st.session_state["result"] = result
        st.session_state["stage"] = "reading"
        st.rerun()

    def _result(self) -> SubmissionResult:
        """Return the submission result kept for this visit."""
        return st.session_state["result"]
