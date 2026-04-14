from dotenv import load_dotenv
from flask import Blueprint, request
import finnhub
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


# @finnRouter.route('/search-specific', methods=['POST'])
# def get_company_specific():
#     content = request.get_json()
#     print(content.get('value'))
#     return finnhub_client.stock_symbols(content.get('value'))