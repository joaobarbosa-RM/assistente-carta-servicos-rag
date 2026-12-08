from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from consulta_routes import consulta_router
from documentos_routes import documentos_router

app = FastAPI(title="Assistente da Carta de Serviços")

app.include_router(consulta_router)
app.include_router(documentos_router)

# o front fica na pasta frontend e abre em http://127.0.0.1:8000
# (esta linha precisa ser a última, senão ela "engole" as rotas da API)
app.mount("/", StaticFiles(directory=Path(__file__).parent / "frontend", html=True), name="frontend")


# uvicorn main:app --reload