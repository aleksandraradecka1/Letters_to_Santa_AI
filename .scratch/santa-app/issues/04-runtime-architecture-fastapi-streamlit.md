# Runtime architecture: FastAPI and Streamlit together

Type: grilling
Status: claimed
Blocked by: 02
Assignee: none

## Question

How should the app be structured at runtime so a FastAPI backend and a Streamlit front end coexist on Streamlit Community Cloud? Choose between a separately deployed HTTP service and an in-process service layer with a thin FastAPI app for local/API use, and decide where session state, caching, configuration, and the LangGraph pipeline live. The answer must name the module boundaries an implementer will create.
