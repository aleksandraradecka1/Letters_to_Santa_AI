# Runtime architecture: FastAPI and Streamlit together

Type: grilling
Status: resolved
Blocked by: 02
Assignee: none

## Question

How should the app be structured at runtime so a FastAPI backend and a Streamlit front end coexist on Streamlit Community Cloud? Choose between a separately deployed HTTP service and an in-process service layer with a thin FastAPI app for local/API use, and decide where session state, caching, configuration, and the LangGraph pipeline live. The answer must name the module boundaries an implementer will create.

## Answer

The app is Streamlit-only. There is no separately deployed HTTP service and no FastAPI anywhere, because Streamlit Community Cloud runs exactly one `streamlit run` process and exposes only its port.

### Module boundaries

An implementer creates:

- Top-level `app.py`, the Streamlit entry script; it hosts the Streamlit UI code.
- `src/letters_to_santa_ai/services/`, the in-process service layer: orchestration glue that runs the letter-processing pipeline in-process and wires the workflow to the clients.
- `src/letters_to_santa_ai/workflow/`, the LangGraph graph: typed state, nodes, and edges.
- `src/letters_to_santa_ai/clients/`, external API clients: OpenRouter for letter extraction, Channel3 for product search, geocoding.
- Top-level `config.yaml`, loaded by a single typed dataclass loader.

### Where state, caching, configuration, and the pipeline live

- Session state lives in Streamlit `session_state`, UI-only and per-tab; the service layer is stateless.
- Caching uses `st.cache_data` for repo reads (config, demo artifacts) and `st.cache_resource` singletons for API clients; nothing is persisted to disk.
- Configuration is the top-level `config.yaml`, loaded by one typed dataclass loader.
- The LangGraph pipeline lives in the `workflow/` subpackage and is invoked in-process by the service layer.
- Secrets come from `.env` locally via python-dotenv and from Streamlit Secrets on Cloud (root keys are injected as environment variables).
