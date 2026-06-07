from flask import Flask
from flask_cors import CORS
from routes.finnRoutes import finnRouter
from routes.alphaRoute import alphaRouter
from routes.databaseRoute import dbRouter, bcrypt
from db import db, cache
from dotenv import load_dotenv
import os


load_dotenv()

app = Flask(__name__)

CORS(app)

DB_NAME =  os.environ.get("DB_NAME") 
DB_HOST =  os.environ.get("DB_HOST") 
DB_USER =  os.environ.get("DB_USER") 
DB_PASSWORD =  os.environ.get("DB_PASSWORD")
DB_URL =  os.environ.get("DB_URL")

app.config["SQLALCHEMY_DATABASE_URI"] = DB_URL

db.init_app(app)
bcrypt.init_app(app)
cache.init_app(app)

app.register_blueprint(dbRouter)
app.register_blueprint(alphaRouter)
app.register_blueprint(finnRouter)

@app.route("/")
def hello_world():
    return "<p>Hello, World!</p>"