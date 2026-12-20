# 12: Route map rendering

**What to build:** Route rendering — car-mode routes via streamlit-folium with live OpenStreetMap tiles as the background map, the route as a polyline and stop Addresses as markers; Sleigh Mode arcs densified into polylines for display (densification max vertex count from config); client-side animated presentation (sleigh moves along the densified arc polylines; car moves along the street polyline; no committed animation assets); Base of Operations search box defaulting to Rovaniemi, Finland; base search failure keeps Rovaniemi with the exact message "Santa couldn't find that base — he'll start from his home in Rovaniemi!".

**Blocked by:** 01, 02, 07, 08

**Status:** ready-for-agent

- [ ] rendering tests with fake geometry for car and sleigh modes
- [ ] base search failure test
