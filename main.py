from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from api.users import router as users_router
from api.videos import router as videos_router
from api.chat import router as chat_router
from dotenv import load_dotenv
from mcp_server import mcp_app
from helpers.openai import create_chatkit_session

load_dotenv()
app = FastAPI()
app.title = "Tubiversity API with MCP"




@app.get('/api/status/', tags=['API Home'], summary='API Status', description='Check the status of the API')
def app_status():
	"""
	Retrieve API status
	"""
	return {'api_status': 'OK'}


@app.post('/api/chatkit', tags=['Chatkit Endpoint'])
def get_chatkit_session():
	session = create_chatkit_session()
	return JSONResponse(content={ 'client_secret': session.client_secret }, status_code=200)




app.include_router(
	router=users_router,
	prefix='/api/users',
)

app.include_router(
	router=videos_router,
	prefix='/api/videos',
)

app.include_router(
	router=chat_router,
)


combined_app = FastAPI(
    title="Tubiversity API with MCP",
	docs_url='/api',

    routes=[
        *mcp_app.routes,  # MCP routes
        *app.routes,      # Original API routes
    ],
    lifespan=mcp_app.lifespan,
)


combined_app.add_middleware(
	CORSMiddleware,
	allow_origins=["*"],
	allow_credentials=True,
	allow_methods=["*"],
	allow_headers=["*"],
)


app = combined_app