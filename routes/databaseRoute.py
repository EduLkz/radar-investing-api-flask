from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
from sqlalchemy import text
from db import db
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
from collections import defaultdict
import base64
import os
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import jwt
from .alphaRoute import get_performance, get_historical_data
import requests

SECRET_KEY = os.environ.get("SECRET_KEY")
CONFIRM_KEY = os.environ.get("CONFIRM_KEY")
SALT_PWD = os.environ.get("SALT_PW")

EMAIL_API_URL = 'http://localhost:8080'

dbRouter = Blueprint('dbRouter', __name__)
bcrypt = Bcrypt()

@dbRouter.route("/login-user", methods=['POST'])
def login():
    try:
        content = request.get_json()
        email = content.get('email')
        password = content.get('password')

        print(content)
        fernet = Fernet(password_crypt(SALT_PWD, email))

        result = db.session.execute(
            text('SELECT status, mensagem, dados FROM public.fn_usuario_login(:email)'), 
            {"email": email}
        ).fetchone()
        db.session.commit()
        user = result.dados;

        try:
            db_pass = fernet.decrypt(user['senha'].encode()).decode('utf-8')
        except Exception as e2:
            return 'O login falhou', 401

        try:
            check_password = bcrypt.check_password_hash(db_pass , str(password))
        except Exception as e2:
            print(e2)

        if not check_password :
            return 'Senha errada', 401
        user_dict = {
            "nome": user['nome'],
            "email": user['email'],
            "phone": user['tel'],
            "cpf": user['cpf'],
            "confirmado": user['confirmado']
        }
        token = jwt.encode( {"user": user_dict, "exp": datetime.utcnow() + timedelta(days=15) },
            SECRET_KEY,
            algorithm="HS256"
        )
        return jsonify(token=token), 200
    except Exception as e:
        return e , 400


@dbRouter.route("/validate-login", methods=['POST'])
def validatelogin():
    try:
        auth_header = request.headers.get('Authorization')
        token = auth_header.split()[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])

        user = payload['user']

        return jsonify(user), 200
    except Exception as e:
        return 'token invalido', 500


@dbRouter.route("/register-user", methods=['POST'])
def registerUser():
    try:
        content = request.get_json()

        nome = content.get('nome')
        tel = content.get('tel')
        email = content.get('email')
        cpf = content.get('cpf')
        senha = content.get('senha')

        fernet = Fernet(password_crypt(SALT_PWD, email))
        password = fernet.encrypt(bcrypt.generate_password_hash(senha))
        password_str = password.decode()  

        token = jwt.encode( {"email": email, "purpose": "email_activation", "exp": datetime.utcnow() + timedelta(minutes=15) },
            CONFIRM_KEY,
            algorithm="HS256"
        )
        print(token)
        result = db.session.execute(text('SELECT status, mensagem ' \
        'FROM public.fn_usuario_registrar(:nome, :tel, :email, :cpf, :senha, :token)'), {
            "nome": nome,
            "tel": tel,
            "email": email,
            "cpf": cpf,
            "senha": password_str,
            "token": token
        }).fetchone()

        db.session.commit()
        
        status, mensagem = result

        if status == 1:
            disparar_email_ativacao(email, nome, token)
            return 'Usuário criado com sucesso', 201
        else:
            return 'Erro ao criar usuário: ' + mensagem , 400
    except Exception as e:
        return 'erro ao criar usuário' + str(e), 500


@dbRouter.route("/request-confirm-email", methods=['POST'])
def requestConfirmEmail():
    try:
        content = request.get_json()

        email = content.get('email')
        nome =  content.get('nome')
        
        token = jwt.encode( {"email": email, "purpose": "email_activation", "exp": datetime.utcnow() + timedelta(minutes=15) },
            CONFIRM_KEY,
            algorithm="HS256"
        )

        result = db.session.execute(text('SELECT status, mensagem ' \
        'FROM public.fn_update_token(:email, :token)'), {
            "email": email,
            "token": token
        }).fetchone()

        db.session.commit()

        if(result.status == 0):
            return 'Usuario não encontrado', 404
        
        print('ENVIO EMAIL')
        status, msg = disparar_email_ativacao(email, nome, token)
        print(status)
        if status == False:
            return 'Falha ao se conectar com serviço de email', 500

        return 'token atualizado', 200
    except Exception as e:
        return 'erro ao criar usuário' + str(e), 500

@dbRouter.route("/confirm-email", methods=['GET'])
def confirmEmail():
    try:
        token = request.args.get('token')
        try:
            data = jwt.decode(token, CONFIRM_KEY, algorithms=['HS256'])
            user_email = data['email']

            if data.get('purpose') != 'email_activation':
                return jsonify({'message': 'Token inválido para esta operação'}), 400

            result = db.session.execute(text('SELECT status, mensagem ' \
            'FROM public.fn_validar_usuario(:email, :token)'), {
                "email": user_email,
                "token": token
            }).fetchone()

            db.session.commit()
            
            status, mensagem = result

            if status == 0:
                return '<h2>Erro ao confirmar email: ' + mensagem + '</h2>', 400
            else:
                return '<h2>Email confirmado com sucesso</h2>', 200

        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Link Expirado'}), 400
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Link Invalido'}), 400

    except Exception as e:
        return 'Erro na verificação do email', 500


@dbRouter.route("/request-reset-password", methods=['POST'])
def request_reset_password():
    try:
        content = request.get_json()
        email = content.get('email')

        if not email:
            return jsonify({'message': 'O e-mail é obrigatório'}), 400

        token = jwt.encode( 
            {"email": email, "purpose": "password_reset", "exp": datetime.utcnow() + timedelta(minutes=15)},
            CONFIRM_KEY,
            algorithm="HS256"
        )

        result = db.session.execute(text('''
            SELECT status, mensagem, nome 
            FROM public.fn_update_token(:email, :token)
        '''), {
            "email": email,
            "token": token
        }).fetchone()

        db.session.commit()

        status, mensagem, nome_do_banco = result

        if status == 0:
            return jsonify({'message': 'Usuário não encontrado'}), 404
        
        print(f'ENVIO EMAIL PARA: {nome_do_banco}')
        
        status_email, msg = disparar_email_recuperacao(email, nome_do_banco, token)
        
        if not status_email:
            return jsonify({'message': 'Falha ao se conectar com serviço de email'}), 500

        return jsonify({'message': 'Link de recuperação enviado com sucesso!'}), 200

    except Exception as e:
        db.session.rollback()
        print(f"Erro ao solicitar reset: {e}")
        return jsonify({'message': 'Erro interno ao processar a solicitação'}), 500

@dbRouter.route("/reset-password", methods=['POST'])
def reset_password():
    try:
        data_request = request.json
        token = data_request.get('token')
        nova_senha = data_request.get('novaSenha')

        data = jwt.decode(token, CONFIRM_KEY, algorithms=['HS256'])
        
        if data.get('purpose') != 'password_reset':
            return jsonify({'message': 'Token inválido para esta operação'}), 400

        email = data['email']

        fernet = Fernet(password_crypt(SALT_PWD, email))
        password = fernet.encrypt(bcrypt.generate_password_hash(nova_senha))
        password_str = password.decode()  

        result = db.session.execute(text('''
            SELECT status, mensagem 
            FROM public.fn_redefinir_senha(:email, :nova_senha, :token)
        '''), {
            "email": email,
            "nova_senha": password_str,
            "token": token
        }).fetchone()

        db.session.commit()
        status, mensagem = result

        if status == 0:
            return jsonify({'message': mensagem}), 400
        
        return jsonify({'message': 'Senha redefinida com sucesso!'}), 200

    except jwt.ExpiredSignatureError:
        return jsonify({'message': 'O link de redefinição expirou.'}), 400
    except jwt.InvalidTokenError:
        return jsonify({'message': 'Link inválido.'}), 400


@dbRouter.route('/reset-password-confirmed', methods=['POST'])
def reset_password_confirmed():
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return jsonify({'message': auth_validation[0]}), auth_validation[1]
        
    content = request.get_json()

    email = content.get('email')
    senha_antiga = content.get('senha') 
    nova_senha = content.get('novaSenha')

    if not email or not senha_antiga or not nova_senha:
        return jsonify({'message': 'Campos obrigatórios ausentes'}), 400

    try:
        result = db.session.execute(
            text('SELECT status, mensagem, dados FROM public.fn_usuario_login(:email)'), 
            {"email": email}
        ).fetchone()
        
        status, mensagem, user = result

        if status == 0 or not user:
            return jsonify({'message': 'Usuário não encontrado'}), 404

        fernet = Fernet(password_crypt(SALT_PWD, email))
        try:
            db_pass = fernet.decrypt(user['senha'].encode()).decode('utf-8')
        except Exception as e2:
            print(f"Erro no Fernet: {e2}")
            return jsonify({'message': 'Ocorreu um erro ao validar a segurança'}), 401

        check_password = False
        try:
            check_password = bcrypt.check_password_hash(db_pass, str(senha_antiga))
        except Exception as e2:
            print(f"Erro no Bcrypt: {e2}")

        if not check_password:
            return jsonify({'message': 'A senha atual está errada'}), 401

        nova_password_encrypted = fernet.encrypt(bcrypt.generate_password_hash(nova_senha))
        password_str = nova_password_encrypted.decode()  

        result2 = db.session.execute(text('''
            SELECT status, mensagem 
            FROM public.fn_redefinir_senha(:email, :nova_senha)
        '''), {
            "email": email,
            "nova_senha": password_str,
        }).fetchone()
        
        db.session.commit()
        
        status2, mensagem2 = result2
        if status2 == 0:
            return jsonify({'message': mensagem2}), 400
            
        return jsonify({'message': 'Senha atualizada com sucesso!'}), 200

    except Exception as e:
        db.session.rollback()
        print(f"Erro ao alterar senha pelo perfil: {e}")
        return jsonify({'message': 'Erro interno ao processar a solicitação'}), 500




        







        









@dbRouter.route('/api/stocks/buy', methods=['POST'])
def add_stock_purchase():
        
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    

    data = request.get_json()
    
    symbol = data.get('symbol')
    quantity = data.get('quantity')
    price = data.get('price')
    email = data.get('email')

    
    if not all([symbol, quantity, price, email]):
        return jsonify({"error": "Dados incompletos"}), 400

    try:
        
        sql = text("""
            SELECT p_status, p_mensagem 
            FROM public.fn_compra_acao(:email, :symbol, :quantity, :price)
        """)
        
        
        res = db.session.execute(sql, {
            'email': email,
            'symbol': symbol,
            'quantity': quantity,
            'price': price
        }).fetchone()
        
        db.session.commit()
        
        
        if res and res.p_status == 1:
            return jsonify({
                "status": "success", 
                "message": res.p_mensagem
            }), 201
        else:
            
            return jsonify({
                "status": "error",
                "message": res.p_mensagem if res else "Erro desconhecido na operação."
            }), 400

    except Exception as e:
        
        db.session.rollback()
        return jsonify({
            "status": "error",
            "error": "Falha interna ao processar a compra"
        }), 500



@dbRouter.route('/api/stocks/preview-sale', methods=['POST'])
def get_sale_preview():
        
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]


    data = request.get_json()
    print(data)
    email = data.get('email')
    symbol = data.get('symbol')
    quantity = float(data.get('quantity'))
    hist = get_historical_data(symbol)
    recent_date = list(hist)[0]
    current_market_price = float(hist[recent_date]["4. close"])

    if not all([email, symbol, quantity]):
        print(0)
        return jsonify({"error": "Dados incompletos para a prévia"}), 400

    try:
        sql = text("""
            SELECT id_lote, quantidade_a_consumir, valor_compra_original, data_compra_lote 
            FROM public.previa_venda_acao(:email, :symbol, :quantity)
        """)
        
        lotes = db.session.execute(sql, {
            'email': email,
            'symbol': symbol,
            'quantity': quantity
        }).fetchall()

        if not lotes:
            print(1)
            return jsonify({"error": "Ações insuficientes ou erro ao gerar prévia"}), 400

        custo_original_total = 0.0
        detalhes_lotes = []

        for lote in lotes:
            custo_lote = float(lote.quantidade_a_consumir) * float(lote.valor_compra_original)
            custo_original_total += custo_lote
            
            detalhes_lotes.append({
                "lote_id": lote.id_lote,
                "quantidade": float(lote.quantidade_a_consumir),
                "valor_compra_unidade": float(lote.valor_compra_original),
                "data_compra": lote.data_compra_lote.strftime("%Y-%m-%d %H:%M:%S")
            })

        valor_bruto_venda = quantity * current_market_price
        lucro_estimado = valor_bruto_venda - custo_original_total

        return jsonify({
            "status": "success",
            "preview": {
                "quantidade_venda": quantity,
                "custo_original_total": round(custo_original_total, 2), 
                "valor_bruto_venda": round(valor_bruto_venda, 2),       
                "lucro_prejuizo": round(lucro_estimado, 2),
                "lotes_afetados": detalhes_lotes
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        print({"error": str(e).split('\n')[0]})
        return jsonify({"error": str(e).split('\n')[0]}), 400



@dbRouter.route('/api/stocks/make-sale', methods=['POST'])
def confirm_stock_sale():
        
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    

    data = request.get_json()
    
    email = data.get('email')
    symbol = data.get('symbol')
    quantity = float(data.get('quantity'))

    if not all([email, symbol, quantity]):
        return jsonify({"error": "Dados incompletos para efetivação"}), 400

    try:
        sql_carteira = text("""
            SELECT c.balanco 
            FROM public.carteira c
            INNER JOIN public.usuario u ON u.id = c.usuario_id
            WHERE u.email = :email AND u.desativado = false
        """)
        carteira = db.session.execute(sql_carteira, {'email': email}).fetchone()

        if not carteira:
            return jsonify({"error": "Carteira não encontrada"}), 404

        balanco_atual = float(carteira.balanco)

        sql_previa = text("""
            SELECT quantidade_a_consumir, valor_compra_original 
            FROM public.previa_venda_acao(:email, :symbol, :quantity)
        """)
        lotes = db.session.execute(sql_previa, {
            'email': email,
            'symbol': symbol,
            'quantity': quantity
        }).fetchall()

        custo_original_removido = sum(
            float(l.quantidade_a_consumir) * float(l.valor_compra_original) 
            for l in lotes
        )

        novo_balanco = balanco_atual - custo_original_removido

        if novo_balanco < 0: 
            novo_balanco = 0.0

        sql_efetivar = text("""
            SELECT p_status, p_mensagem 
            FROM public.fn_efetivar_venda_acao(:email, :symbol, :quantity, :novo_balanco)
        """)
        
        res = db.session.execute(sql_efetivar, {
            'email': email,
            'symbol': symbol,
            'quantity': quantity,
            'novo_balanco': novo_balanco
        }).fetchone()

        db.session.commit()

        if res and res.p_status == 1:
            return jsonify({
                "status": "success",
                "message": res.p_mensagem,
                "data": {
                    "balanco_anterior": round(balanco_atual, 2),
                    "balanco_atualizado": round(novo_balanco, 2),
                    "custo_abatido": round(custo_original_removido, 2)
                }
            }), 200
        else:
            return jsonify({"error": res.p_mensagem if res else "Erro ao efetivar venda"}), 400

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Falha na transação: {str(e).split('\n')[0]}"}), 500



@dbRouter.route('/api/stocks/performance', methods=['POST'])
def get_portfolio_performance():
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]


    try:
       
        data = request.get_json()
        email = data.get('email')
        
        sql = text("SELECT * FROM public.fn_get_composicao_carteira(:email)")
        dados_banco = db.session.execute(sql, {'email': email}).fetchall()
        print(dados_banco)

        if not dados_banco:
            return jsonify({
            "invested_value": 0,
            "market_balue": 0,
            "profit": 0,
            "performance": f"{0}%"
        }), 200

        valor_investido = float(dados_banco[0].balanco_total)
        valor_mercado_atual = 0.0

        for linha in dados_banco:
            preco_atual = get_performance(linha.simbolo) 
            print(preco_atual)

            valor_mercado_atual += float(linha.qtd_total) * float(preco_atual)
        
        lucro = valor_mercado_atual - valor_investido
        rentabilidade = (lucro / valor_investido * 100) if valor_investido > 0 else 0

        return jsonify({
            "invested_value": round(valor_investido, 2),
            "market_balue": round(valor_mercado_atual, 2),
            "profit": round(lucro, 2),
            "performance": f"{round(rentabilidade, 2)}%"
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Falha na transação: {str(e).split('\n')[0]}"}), 500


@dbRouter.route('/api/stocks/variation', methods=['POST'])
def get_stock_variation():
    
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    
    
    data = request.get_json()
    email = data.get('email')

    if not email:
        return jsonify({"error": "Email é obrigatório"}), 400

    sql = text("SELECT * FROM public.fn_get_variacao_por_ativo(:email)")
    ativos = db.session.execute(sql, {'email': email}).fetchall()

    if not ativos:
        return jsonify({
        "status": "success",
        "variation_details": [
            {
                "symbol": '',
                "current_price": 0,
                "medium_price": 0,
                "percentual_variation": f"0%"
            }
        ]
    }), 200

    detalhes_variacao = []

    for ativo in ativos:
        try:
            preco_atual = float(get_performance(ativo.simbolo_acao))
            preco_medio = float(ativo.preco_medio_ponderado)
            
            variacao = ((preco_atual - preco_medio) / preco_medio) * 100
        except (ValueError, TypeError):
            variacao = 0.0
        
        detalhes_variacao.append({
            "symbol": ativo.simbolo_acao,
            "current_price": round(float(preco_atual), 2),
            "medium_price": round(preco_medio, 2),
            "percentual_variation": f"{round(variacao, 2)}%"
        })

    return jsonify({
        "status": "success",
        "variation_details": detalhes_variacao
    }), 200



@dbRouter.route('/api/stocks/total-profit', methods=['POST'])
def get_total_profit():
    
    
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    

    data = request.get_json()
    email = data.get('email')

    if not email:
        return jsonify({"error": "Email é obrigatório"}), 400
    
    sql_balanco = text("SELECT public.fn_get_total_investido_carteira(:email)")
    res = db.session.execute(sql_balanco, {'email': email}).scalar()
    valor_investido = float(res or 0)
    
    sql_ativos = text("SELECT simbolo_acao, quantidade FROM public.acao_carteira ac JOIN public.carteira c ON ac.carteira_id = c.id JOIN public.usuario u ON u.id = c.usuario_id WHERE u.email = :email")
    ativos = db.session.execute(sql_ativos, {'email': email}).fetchall()
    
    valor_mercado_atual = 0.0
    for item in ativos:
        
        preco_atual = float(get_performance(item.simbolo_acao))
        valor_mercado_atual += float(item.quantidade) * float(preco_atual)
    
    lucro_total = valor_mercado_atual - valor_investido

    return jsonify({
        "profit": round(lucro_total, 2),
        "investiment": round(valor_investido, 2),
        "current_market_value": round(valor_mercado_atual, 2)
    }), 200


@dbRouter.route('/api/balance', methods=['POST'])
def get_current_balance():
    data = request.get_json()
    email = data.get('email')

    if not email:
        return jsonify({"error": "Email é obrigatório"}), 400

    
    sql = text("SELECT public.fn_get_balanco_atual(:email)")
    res = db.session.execute(sql, {'email': email}).scalar()

    if res is None:
        return jsonify({
            "balance": float(0)
        }), 200

    return jsonify({
        "balance": float(res)
    }), 200


@dbRouter.route('/api/stocks', methods=['POST'])
def get_user_acoes():
    data = request.get_json()
    email = data.get('email')

    if not email:
        return jsonify({"error": "Email é obrigatório"}), 400

    sql = text("SELECT * FROM public.fn_get_acoes(:email)")
    
    try:
        res = db.session.execute(sql, {'email': email}).mappings().all()
        
        acoes_agrupadas = {}
        
        for row in res:
            symbol = row['simbolo_acao']
            qnt = float(row['quantidade'])
            value = float(row['valor_compra']) 
            
            custo_lote = qnt * value
            
            if symbol in acoes_agrupadas:
                acoes_agrupadas[symbol]['qnt'] += qnt
                acoes_agrupadas[symbol]['custo_total'] += custo_lote
            else:
                acoes_agrupadas[symbol] = {
                    'qnt': qnt,
                    'custo_total': custo_lote
                }
        
        acoes = []
        for symbol, dados in acoes_agrupadas.items():
            quantidade_total = dados['qnt']
            
            preco_medio = (dados['custo_total'] / quantidade_total) if quantidade_total > 0 else 0
            
            acoes.append({
                "symbol": symbol,
                "qnt": quantidade_total,
                "value": round(preco_medio, 2) 
            })
        return jsonify({
            "acoes": acoes
        }), 200

    except Exception as e:
        return jsonify({"error": "Erro interno ao processar a requisição"}), 500



@dbRouter.route('/api/stocks/chart', methods=['POST'])
def get_portfolio_chart_data():
    try:
        data = request.get_json()
        email = data.get('email')
        
        sql = text("SELECT * FROM public.fn_get_composicao_carteira(:email)")
        dados_banco = db.session.execute(sql, {'email': email}).fetchall()

        if not dados_banco:
            return jsonify([]), 200

        valor_investido = float(dados_banco[0].balanco_total)
        
        valores_por_data = defaultdict(float)
        for linha in dados_banco:
            simbolo = linha.simbolo
            qtd = float(linha.qtd_total)
            
            historico_diario = get_historical_data(simbolo) 
            
            if historico_diario == -1:
                continue 
                
            for data_str, valores in historico_diario.items():
                preco_fechamento = float(valores['4. close'])
                valores_por_data[data_str] += (preco_fechamento * qtd)

        chart_data = []
        
        for data_str in sorted(valores_por_data.keys()):
            valor_mercado_no_dia = valores_por_data[data_str]
            lucro_no_dia = valor_mercado_no_dia - valor_investido
            
            chart_data.append({
                "date": data_str,
                "4. close": str(round(lucro_no_dia, 2))
            })

        return jsonify(chart_data[-30:]), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Erro interno ao gerar dados do gráfico"}), 500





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
    
def password_crypt(password, salt):
    salt_bytes = salt if isinstance(salt, bytes) else salt.encode('utf-8')
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt_bytes,
        iterations=1024
    )
    print(1)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def disparar_email_ativacao(email, nome, token):
    url = EMAIL_API_URL+"/v1/enviar-ativacao"
    payload = {
        "email": email,
        "name": nome,
        "token": token
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5)
        
        response.raise_for_status()
        
        return True, "E-mail enfileirado com sucesso."
    
    except requests.exceptions.RequestException as e:
        print(f"Erro ao conectar com o microsserviço de e-mail: {e}")
        return False, str(e)
    
def disparar_email_recuperacao(email, nome, token):
    url = EMAIL_API_URL + "/v1/enviar-recuperacao" 
    
    payload = {
        "email": email,
        "name": nome,
        "token": token
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
        
        return True, "E-mail de redefinição enfileirado com sucesso."
    
    except requests.exceptions.RequestException as e:
        print(f"Erro ao conectar com o microsserviço de e-mail (recuperação): {e}")
        return False, str(e)