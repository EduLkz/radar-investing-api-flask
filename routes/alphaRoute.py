from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
import requests
import os
from mock import user

load_dotenv()
alphaRouter = Blueprint('alphaRouter', __name__)
url = 'https://www.alphavantage.co'

@alphaRouter.route('/search-specific', methods=['POST'])
def get_company_specific():
    try:
        content = request.get_json()
        symbol = content.get('value')
        requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={os.environ.get("apiAlphaKey")}'
        res = requests.get(requestUrl)

        meta_data = res.json()["Meta Data"]
        daily = res.json()["Time Series (Daily)"]
        first_value = list(daily)[0]

        response_data = {
            "Meta Data": meta_data,
            "Time Series (Daily)": daily[first_value]
        }
        print(response_data)
        return jsonify(response_data), 200
    except Exception as e:
        return e, 400

@alphaRouter.route('/search-daily', methods=['POST'])
def get_company_daily():
    try:
        content = request.get_json()
        symbol = content.get('value')
        requestUrl = f'{url}/query?function=TIME_SERIES_DAILY&symbol={symbol}&apikey={os.environ.get("apiAlphaKey")}'
        res = requests.get(requestUrl)

        # meta_data = res.json()["Meta Data"]
        daily = res.json()["Time Series (Daily)"]

        response_data = daily
        print(response_data)
        return jsonify(response_data), 200
    except Exception as e:
        return e, 400
    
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
    
@alphaRouter.route('/get-user-symbols', methods=['GET'])
def get_user_symbols():
    try:
        # content = request.get_json()
        # symbol = content.get('user')

        return jsonify(user_symbols), 200
    except Exception as e:
        return e, 400
    
