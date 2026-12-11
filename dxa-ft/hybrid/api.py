from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from .common import DEFAULT_RELEASE
from .service import HybridService


class SearchRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator('question')
    @classmethod
    def not_blank(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError('Question must contain at least two non-whitespace characters')
        return value


class AnswerRequest(SearchRequest):
    use_model: bool = False


def create_app(release=None, model_python=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.service = HybridService(release or Path(os.getenv('DXA_RELEASE', str(DEFAULT_RELEASE))),
                                         model_python or os.getenv('DXA_MODEL_PYTHON'))
        yield

    app = FastAPI(title='DXA-FT offline hybrid troubleshooting', version='1.0.0', lifespan=lifespan)

    def service():
        if not hasattr(app.state, 'service'):
            raise HTTPException(503, 'Index is not loaded')
        return app.state.service

    @app.get('/health')
    def health():
        return {'status': 'ok', 'stage_8_started': False}

    @app.get('/ready')
    def ready():
        svc = service()
        return {'status': 'ready', 'backend': svc.index.config['backend'],
                'indexed_vectors': len(svc.index.docs), 'chunks': len(svc.index.chunks),
                'model_status': svc.model_status, 'production_quality_approved': False}

    @app.post('/search')
    def search(body: SearchRequest):
        return {'results': service().index.search(body.question, body.top_k)}

    @app.get('/chunks/{chunk_id}')
    def chunk(chunk_id: str):
        row = service().index.chunks.get(chunk_id)
        if row is None:
            raise HTTPException(404, 'Chunk not found')
        return row

    @app.post('/answer')
    def answer(body: AnswerRequest):
        return service().answer(body.question, body.top_k, body.use_model)

    return app


app = create_app()
