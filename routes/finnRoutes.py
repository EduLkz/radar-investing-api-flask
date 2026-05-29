from dotenv import load_dotenv
from flask import Blueprint, request
import finnhub
import requests
import os

load_dotenv()
finnhub_client = finnhub.Client(os.environ.get("apiFinnKey"))
finnRouter = Blueprint('finnRouter', __name__)

@finnRouter.route('/search-company', methods=['POST'])
def get_company():
    try:
        content = request.get_json()
        return finnhub_client.symbol_lookup(content.get('value')), 200
    except Exception as e:
        return e, 400


@finnRouter.route('/world-currency', methods=['GET'])
def get_currency():
    requestUrl = 'https://economia.awesomeapi.com.br/last/USD-BRL,EUR-BRL,BTC-BRL,RUB-BRL,ARS-BRL,ZAR-BRL,HKD-BRL,JPY-BRL'
    res = requests.get(requestUrl)

    data = res.json()
    return data, 200


@finnRouter.route('/market-news', methods=['GET'])
def get_news():
    try:
        return finnhub_client.general_news('general', min_id=0), 200
    except Exception as e:
        return e, 400