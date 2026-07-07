from flask import Flask, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
import os

from db import db, cache, limiter
from dotenv import load_dotenv

from routes.finnRoutes import finnRouter
from routes.alphaRoute import alphaRouter
from routes.databaseRoute import dbRouter, bcrypt


load_dotenv()

app = Flask(__name__)

app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

origins_env = os.getenv("CORS_ALLOWED_ORIGINS")
DOMINIOS_PERMITIDOS = [origem.strip() for origem in origins_env.split(",")]

CORS(app, origins=DOMINIOS_PERMITIDOS, supports_credentials=True)


DB_NAME =  os.environ.get("DB_NAME") 
DB_HOST =  os.environ.get("DB_HOST") 
DB_USER =  os.environ.get("DB_USER") 
DB_PASSWORD =  os.environ.get("DB_PASSWORD")
DB_URL =  os.environ.get("DB_URL")

app.config["SQLALCHEMY_DATABASE_URI"] = DB_URL

limiter.init_app(app)
db.init_app(app)
bcrypt.init_app(app)
cache.init_app(app)

app.register_blueprint(dbRouter)
app.register_blueprint(alphaRouter)
app.register_blueprint(finnRouter)

@app.errorhandler(429)
def erro_limite_excedido(e):
    """Customiza a resposta caso o usuário atinja o limite de requisições"""
    return jsonify({
        "erro": "Muitas requisições",
        "mensagem": "Você atingiu o limite permitido. Tente novamente mais tarde."
    }), 429

@app.errorhandler(500)
def erro_interno(e):
    """Evita que o Flask mostre telas com caminhos de pastas e códigos Python ao usuário final"""
    return jsonify({
        "erro": "Erro Interno",
        "mensagem": "Ocorreu um problema inesperado em nosso servidor."
    }), 500

PORT = os.getenv("PORT")
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT|5000)