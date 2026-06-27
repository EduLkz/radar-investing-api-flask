from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
from sqlalchemy import text
from db import db
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
from collections import defaultdict
import os
import jwt
from .alphaRoute import get_performance, get_historical_data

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
    check_password = bcrypt.check_password_hash(user[4] , str(password))
    if not check_password :
        return 'Senha errada', 401

    user_dict = {
        "nome": user[0],
        "email": user[2],
        "phone": user[1],
        "cpf": user[3],
    }

    token = jwt.encode( {"user": user_dict, "exp": datetime.utcnow() + timedelta(days=15) },
        SECRET_KEY,
        algorithm="HS256"
    )

    return jsonify(token=token), 200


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














        







        











@dbRouter.route('/api/usuario/login', methods=['POST'])
def login_usuario():
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    data = request.json
    email = data.get("email")
    senha_plana = data.get("senha")

    if not email or not senha_plana:
        return jsonify({"mensagem": "E-mail e senha são obrigatórios."}), 400

    try:
        query = text("""
            SELECT id, nome, senha 
            FROM public.usuario 
            WHERE email = :email AND desativado = false
        """)
        
        user = db.session.execute(query, {"email": email}).fetchone()

        
        if user and bcrypt.check_password_hash(user.senha, senha_plana):
            
            return jsonify({
                "mensagem": "Login realizado com sucesso.", 
                "dados": {
                    "usuario_id": str(user.id),
                    "nome": user.nome
                }
            }), 200
        else:
            
            return jsonify({"mensagem": "Erro: E-mail ou senha incorretos."}), 401

    except Exception as e:
        return jsonify({"erro": "Erro interno do servidor ao realizar login."}), 500



@dbRouter.route('/api/carteira/acao/balanco', methods=['POST'])
def calcular_balanco():
        
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    

    data = request.json
    carteira_id = data.get("carteira_id")
    simbolo = data.get("simbolo").upper()
    
    
    cotacao_atual = float(data.get("cotacao_atual")) 

    try:
        
        query = text("""
            SELECT status, mensagem, dados 
            FROM fn_carteira_listar_compras_simbolo(:carteira_id, :simbolo)
        """)
        
        result = db.session.execute(query, {
            "carteira_id": carteira_id,
            "simbolo": simbolo
        }).fetchone()

        if result.status == 0:
            return jsonify({"mensagem": result.mensagem}), 404

        compras = result.dados 
        
        
        total_quantidade = 0
        custo_total = 0
        
        
        for lote in compras:
            qtd = float(lote['quantidade'])
            valor = float(lote['valor_compra'])
            
            total_quantidade += qtd
            custo_total += (qtd * valor)
            
        
        patrimonio_atual = total_quantidade * cotacao_atual
        lucro_financeiro = patrimonio_atual - custo_total
        
        rentabilidade_percentual = 0
        if custo_total > 0:
            rentabilidade_percentual = (lucro_financeiro / custo_total) * 100

        
        resposta = {
            "simbolo": simbolo,
            "resumo": {
                "quantidade_total": round(total_quantidade, 8),
                "custo_total": round(custo_total, 2),
                "patrimonio_atual": round(patrimonio_atual, 2),
                "lucro_financeiro": round(lucro_financeiro, 2),
                "rentabilidade_percentual": round(rentabilidade_percentual, 2)
            },
            "historico_lotes": compras 
        }

        return jsonify(resposta), 200

    except Exception as e:
        return jsonify({"erro": "Erro interno do servidor ao calcular balanço."}), 500

@dbRouter.route('/api/carteira/acao/vender', methods=['POST'])
def vender_acao_fifo():
    
    auth_header = request.headers.get("Authorization")
    if auth_header:
        auth_validation = Validate_Token(auth_header)
        if auth_validation[1] != 200:
            return auth_validation[0], auth_validation[1]

    
    
    

    data = request.json
    carteira_id = data.get("carteira_id")
    simbolo = data.get("simbolo")
    quantidade_venda = data.get("quantidade_venda")

    
    if not all([carteira_id, simbolo, quantidade_venda]):
        return jsonify({"mensagem": "Os campos carteira_id, simbolo e quantidade_venda são obrigatórios."}), 400

    try:
        
        query = text("""
            SELECT status, mensagem, dados 
            FROM fn_carteira_vender_acao_fifo(:carteira_id, :simbolo, :quantidade_venda)
        """)
        
        result = db.session.execute(query, {
            "carteira_id": carteira_id,
            "simbolo": simbolo.upper(), 
            "quantidade_venda": float(quantidade_venda) 
        }).fetchone()
        
        
        db.session.commit()

        
        if result.status == 1:
            return jsonify({
                "mensagem": result.mensagem, 
                "dados": result.dados
            }), 200
            
        
        return jsonify({"mensagem": result.mensagem}), 400

    except Exception as e:
        
        db.session.rollback()
        
        return jsonify({"erro": "Erro interno do servidor ao processar a venda."}), 500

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
        print(dados_banco[0].balanco_total)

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
        return jsonify({"error": "Carteira não encontrada para este usuário"}), 404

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