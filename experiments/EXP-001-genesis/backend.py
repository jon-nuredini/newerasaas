import asyncio
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:1420', 'http://127.0.0.1:1420', 'tauri://localhost', 'http://tauri.localhost'], allow_methods=['GET','POST'], allow_headers=['Content-Type'])

class Request(BaseModel):
    model_config = ConfigDict(extra='forbid')
    message: str = Field(min_length=1,max_length=500)
    provider: Literal['mock']
    scenario: Literal['normal','error','unavailable','slow','interrupt'] = 'normal'

class Component(BaseModel):
    model_config = ConfigDict(extra='forbid')
    component: Literal['text']
    text: str = Field(max_length=500)

@app.get('/health')
def health(): return {'status':'ok','provider':'mock'}

@app.post('/validate')
def validate(value: Component): return value

@app.post('/stream')
async def stream(value: Request):
    if value.scenario == 'error':
        raise HTTPException(status_code=502, detail='Synthetic provider error')
    if value.scenario == 'unavailable':
        raise HTTPException(status_code=503, detail='Synthetic provider unavailable')
    async def events():
        try:
            if value.scenario == 'slow':
                await asyncio.sleep(20)
            if value.scenario == 'interrupt':
                yield 'Stream started. '
                await asyncio.sleep(10)
            for chunk in ['Mock response: ', value.message, '\n', 'Completed.']:
                yield chunk
                await asyncio.sleep(0.2)
        except asyncio.CancelledError:
            print('EXP001_STREAM_CANCELLED', flush=True)
            raise
    return StreamingResponse(events(),media_type='text/plain')
