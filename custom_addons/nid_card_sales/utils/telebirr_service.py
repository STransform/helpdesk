import requests
import json
from . import tools

class ApplyFabricTokenService:
    def __init__(self, BASE_URL, fabricAppId, appSecret, merchantAppId):
        self.BASE_URL = BASE_URL
        self.fabricAppId = fabricAppId
        self.appSecret = appSecret
        self.merchantAppId = merchantAppId
    
    def applyFabricToken(self):
        headers = {
            "Content-Type": "application/json",
            "X-APP-Key": self.fabricAppId
        }
        payload = {
              "appSecret": self.appSecret
        }
        # Verify=False for now as per user code
        response = requests.post(
            url=f"{self.BASE_URL}/payment/v1/token",
            headers=headers,
            json=payload,
            verify=False
        )
        return response.json()

class CreateOrderService:
    def __init__(self, req, BASE_URL, fabricAppId, appSecret, merchantAppId, merchantCode, notify_url=None):
        self.req = req
        self.BASE_URL = BASE_URL
        self.fabricAppId = fabricAppId
        self.appSecret = appSecret
        self.merchantAppId = merchantAppId
        self.merchantCode = merchantCode
        self.notify_path = notify_url or "http://www.google.com"

    def createOrder(self):
        title = self.req["title"]
        amount = self.req["amount"]
        
        # Get Token
        token_service = ApplyFabricTokenService(self.BASE_URL, self.fabricAppId, self.appSecret, self.merchantAppId)
        token_result = token_service.applyFabricToken()
        fabricToken = token_result.get("token")
        
        if not fabricToken:
            raise Exception(f"Failed to get token: {token_result}")

        # Create Order
        createOrderResult = self.requestCreateOrder(fabricToken, title, amount)
        
        prepayId = createOrderResult.get("biz_content", {}).get("prepay_id")
        if not prepayId:
             raise Exception(f"Failed to get prepay_id: {createOrderResult}")

        rawRequest = self.createRawRequest(prepayId)
        return rawRequest

    def requestCreateOrder(self, fabricToken, title, amount):
        headers = {
            "Content-Type": "application/json",
            "X-APP-Key": self.fabricAppId,
            "Authorization": fabricToken
        }
        payload = self.createRequestObject(title, amount)
        response = requests.post(
            url=f"{self.BASE_URL}/payment/v1/merchant/preOrder",
            headers=headers,
            data=payload,
            verify=False
        )
        return response.json()

    def createRequestObject(self, title, amount):
        biz = {
            "notify_url": self.notify_path,
            "appid": self.merchantAppId,
            "merch_code": self.merchantCode,
            "merch_order_id": self.req.get("order_id") or tools.createMerchantOrderId(),
            "trade_type": "Checkout",
            "title": title,
            "total_amount": amount,
            "trans_currency": "ETB",
            "timeout_express": "120m",
            "business_type": "BuyGoods",
            "payee_identifier": self.merchantCode,
            "payee_identifier_type": "01",
            "payee_type": "5000",
            # "redirect_url": "https://www.bing.com/",
        }
        
        # We need to sign the request. 
        # Typically biz_content is passed as a JSON object in the body, but for signing it might need special handling.
        # Based on user code, we put biz dict into req, sign it, then json dump the whole thing.
        # My tools.sign handles dicts by json.dumping them.
        
        req = {
            "nonce_str": tools.createNonceStr(),
            "method": "payment.preorder",
            "timestamp": tools.createTimeStamp(),
            "version": "1.0",
            "biz_content": biz,   
        }
        
        req["sign_type"] = "SHA256withRSA"
        sign = tools.sign(req)
        req["sign"] = sign
        
        # Send compact JSON to match the signature generation (which uses no spaces)
        return json.dumps(req, separators=(',', ':'))
        
        # IMPORTANT: The biz_content in the final JSON payload must match EXACTLY the string used for signing.
        # tools.sign converted biz_content to a string with separators=(',', ':') and sort_keys=True.
        # We must ensure the final payload uses that same format for the nested dict if we are sending it as a dict.
        # However, usually the API expects the nested object to be a JSON object, not a string.
        # But if the signature verification failed, it means the server reconstructed the string differently.
        # Let's try to ensure consistent dumping.
        
        # Actually, if we send it as a dict, the server will re-serialize it to check signature.
        # If the server expects us to sign the *serialized* version of biz_content, then we did right in tools.py.
        # But if the server expects us to sign the values recursively, that's different.
        # The error says "Verify the sign field failed".
        
        # Let's look at tools.py again. It dumps dict values.
        # If I send `req` as JSON, `biz_content` is a dict. The server receives a dict.
        # The server then likely canonicalizes it to verify signature.
        # If the server's canonicalization differs from `json.dumps(val, separators=(',', ':'), sort_keys=True)`, it fails.
        # Telebirr docs usually imply: key=value&key2={...} where {...} is the value.
        
        return json.dumps(req)

    def createRawRequest(self, prepayId):
        maps = {
            "appid": self.merchantAppId,
            "merch_code": self.merchantCode,
            "nonce_str": tools.createNonceStr(),
            "prepay_id": prepayId,
            "timestamp": tools.createTimeStamp(),
            "sign_type": "SHA256WithRSA" 
        }
        sign = tools.sign(maps)
        maps["sign"] = sign
        
        # Build query string
        rawRequest = ""
        for key in sorted(maps.keys()):
             rawRequest += f"{key}={maps[key]}&"
        return rawRequest[:-1]
