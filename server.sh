# gunicorn -c gunicorn_conf.py -k uvicorn.workers.UvicornWorker main:app
uvicorn main:app --reload --host 0.0.0.0 --port 8000
