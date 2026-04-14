from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
from sqlalchemy import text
from db import db
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
import os
import jwt

SECRET_KEY = os.environ.get("SECRET_KEY")

dbRouter = Blueprint('dbRouter', __name__)
bcrypt = Bcrypt()

@dbRouter.route("/login-user", methods=['POST'])
def login():
    content = request.get_json()

    email = content.get('email')
    password = content.get('password')
    result = db.session.execute(text('SELECT nome, tel, email, cpf, senha FROM usuario where email=:email;'), {"email": email})
    user = result.first();

    check_password = bcrypt.check_password_hash(user._mapping['senha'] , str(password))
    print(check_password)
    if not check_password :
        return 'Senha errada', 401

    user_dict = dict(user._mapping)
    user_dict.pop("senha", None)
    token = jwt.encode( {"user": user_dict, "exp": datetime.utcnow() + timedelta(days=15) },
        SECRET_KEY,
        algorithm="HS256"
    )

    return jsonify(token=token), 200

@dbRouter.route("/update-user", methods=['POST'])
def updateUser():
    auth_header = request.headers.get("Authorization")
    auth_validation = Validate_Token(auth_header);
    if(Validate_Token(auth_header)[1] != 200):
        return auth_validation[0], auth_validation[1]

    return 'teste', 200






def Validate_Token(auth_header):
    if not auth_header:
        return "Acesso negado", 403
    
    parts = auth_header.split()
    if parts[0].lower() != 'bearer' or len(parts) != 2:
        return "Cabeçalho de autorização malformado!", 401
    token = parts[1]

    try:
        jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return 'tudo ok', 200
    except jwt.ExpiredSignatureError:
        return "Faça login novamente.", 401
    except jwt.InvalidTokenError:
        return "Acesso inválido!", 403