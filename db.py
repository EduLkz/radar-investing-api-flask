from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()

from flask_caching import Cache
cache = Cache(config={'CACHE_TYPE': 'SimpleCache'})

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    key_func=get_remote_address, 
    default_limits=["800 per day", "250 per hour"],
    storage_uri="memory://" 
)


from functools import wraps
from flask import request, jsonify
import os
import jwt

SECRET_KEY = os.environ.get("SECRET_KEY")

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        
        if not auth_header:
            return jsonify({"erro": "Acesso negado. Token não fornecido."}), 401
        
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return jsonify({"erro": "Cabeçalho de autorização malformado!"}), 401
            
        token = parts[1]

        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            current_user_id = payload.get("user_id") 
            
        except jwt.ExpiredSignatureError:
            return jsonify({"erro": "Sessão expirada. Faça login novamente."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"erro": "Token inválido. Acesso negado!"}), 403
        return f(current_user_id, *args, **kwargs)
    return decorated