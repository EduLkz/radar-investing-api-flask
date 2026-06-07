from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
import requests
import os
from mock import user
import json
from datetime import datetime
from db import cache

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'resp.json') , 'r', encoding='utf-8') as mock:
    res_mock = json.load(mock)

load_dotenv()
alphaRouter = Blueprint('alphaRouter', __name__)
alpha_key = os.environ.get("apiAlphaKey")


url = 'https://www.alphavantage.co'

@alphaRouter.route('/search-specific', methods=['POST'])
def get_company_specific():
    try:
        # content = request.get_json()
        # symbol = content.get('value')
        # requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={alpha_key}'
        # res = requests.get(requestUrl)

        res = res_mock
        daily = res["Time Series (Daily)"]
        print(daily)
        # meta_data = res.json()["Meta Data"]
        # daily = res.json()["Time Series (Daily)"]
        first_value = list(daily)[0]
        

        # response_data = {
        #     "Meta Data": meta_data,
        #     "Time Series (Daily)": daily[first_value]
        # }
        
        print(daily[first_value])
        return jsonify(daily[first_value]), 200
    except Exception as e:
        return str(e), 400

@alphaRouter.route('/search-daily', methods=['POST'])
def get_company_daily():
    try:
        # content = request.get_json()
        # print(content)
        # symbol = content.get('value')
        # requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={alpha_key}&outputsize=compact'
        # res = requests.get(requestUrl)

        # data = res.json()
        data = res_mock

        # print(data)   
        return jsonify(data), 200
        # return 'd', 200

    except Exception as e:
        print(e)
        return 'e', 400
    
@alphaRouter.route('/search-add', methods=['POST'])
def get_add_specific():
    try:
        content = request.get_json()
        symbol = content.get('value')

        if(symbol not in user.stocks):
            user.stocks.append(symbol)

        return jsonify(user.stocks), 200
    except Exception as e:
        return e, 400
    
@alphaRouter.route('/search-remove', methods=['POST'])
def get_rmv_specific():
    try:
        content = request.get_json()
        symbol = content.get('value')

        if(symbol in user.stocks):
            user.stocks.remove(symbol)
            
        return jsonify(user.stocks), 200
    except Exception as e:
        return e, 400
    

def get_performance():
    try:
        content = request.get_json()
        symbol = content.get('value')
        requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={alpha_key}'
        # res = requests.get(requestUrl)

        res = res_mock
        daily = res["Time Series (Daily)"]

        # print(res.json())
        # meta_data = res.json()["Meta Data"]
        # daily = res.json()["Time Series (Daily)"]
        first_value = list(daily)[0]
        

        # response_data = {
        #     "Meta Data": meta_data,
        #     "Time Series (Daily)": daily[first_value]
        # }
        
        print(daily[first_value]['4. close'])
        return daily[first_value]['4. close']
    except Exception as e:
        msg = f"Falha ao buscar performance para o símbolo {symbol}. Erro: {str(e)}"
        print (msg)
        return -1
    
def get_historical_data(symbol):
    try:
        hoje = datetime.now().strftime('%Y-%m-%d')
        cache_key = f"historico_{symbol}_{hoje}"
        
        dados_em_cache = cache.get(cache_key)

        
        # if dados_em_cache:
        #     return dados_em_cache
        
        # requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={alpha_key}'
        # res = requests.get(requestUrl).json()
        
        res = res_mock 

        cache.set(cache_key, res["Time Series (Daily)"], timeout=86400)
        return res["Time Series (Daily)"]
    except Exception as e:
        print(f"Falha ao buscar histórico para {symbol}: {e}")
        return -1
