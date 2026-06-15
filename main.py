import uvicorn
import webbrowser

from src.config import conf
from src.app import app

if __name__ == "__main__":
    webbrowser.open(f"http://{conf.HOST}:{conf.PORT}")
    uvicorn.run(app, host=conf.HOST, port=conf.PORT)
