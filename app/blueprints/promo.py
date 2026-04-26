from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user
from app.models import PromoCode, db
from datetime import datetime
import logging

promo_bp = Blueprint('promo', __name__)

@promo_bp.route('/validate', methods=['POST'])
@login_required
def validate_promo():
    """
    Validate a promo code for the logged-in user.
    Expects JSON: {"code": "PROMO_CODE"}
    """
    try:
        # Get and validate input
        data = request.get_json()
        if not data:
            return jsonify({'valid': False, 'message': 'No data provided'}), 400
        
        code = data.get('code', '').strip().upper()
        if not code:
            return jsonify({'valid': False, 'message': 'Promo code is required'}), 400
        
        # Query promo code
        promo = PromoCode.query.filter_by(code=code, is_active=True).first()
        
        if not promo:
            logging.info(f"Invalid promo code attempt: {code} by user {current_user.id}")
            return jsonify({'valid': False, 'message': 'Invalid promo code'})
        
        # Check expiry
        if promo.expires_at and promo.expires_at < datetime.utcnow():
            logging.info(f"Expired promo code used: {code} by user {current_user.id}")
            return jsonify({'valid': False, 'message': 'Promo code has expired'})
        
        # Check usage limit
        if promo.usage_limit and promo.used_count >= promo.usage_limit:
            logging.info(f"Usage limit reached for promo code: {code} by user {current_user.id}")
            return jsonify({'valid': False, 'message': 'Promo code usage limit reached'})
        
        # Return success with discount details
        return jsonify({
            'valid': True,
            'code': promo.code,
            'discount_type': promo.discount_type,
            'discount_value': promo.discount_value,
            'min_fare': promo.min_fare,
            'max_discount': promo.max_discount,
            'message': f'{promo.discount_value}{"%" if promo.discount_type == "percentage" else " Rs."} off applied!'
        })
    
    except Exception as e:
        logging.error(f"Error validating promo code: {str(e)}")
        return jsonify({'valid': False, 'message': 'An internal error occurred'}), 500