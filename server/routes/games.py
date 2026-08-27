from flask import jsonify, Response, Blueprint, request
from models import db, Game, Publisher, Category
from sqlalchemy.orm import Query
from sqlalchemy.exc import SQLAlchemyError

# Create a Blueprint for games routes
games_bp = Blueprint('games', __name__)

def get_games_base_query() -> Query:
    return db.session.query(Game).join(
        Publisher, 
        Game.publisher_id == Publisher.id, 
        isouter=True
    ).join(
        Category, 
        Game.category_id == Category.id, 
        isouter=True
    )

@games_bp.route('/api/games', methods=['GET'])
def get_games() -> Response:
    # Use the base query for all games
    games_query = get_games_base_query().all()
    
    # Convert the results using the model's to_dict method
    games_list = [game.to_dict() for game in games_query]
    
    return jsonify(games_list)

@games_bp.route('/api/games/<int:id>', methods=['GET'])
def get_game(id: int) -> tuple[Response, int] | Response:
    # Use the base query and add filter for specific game
    game_query = get_games_base_query().filter(Game.id == id).first()
    
    # Return 404 if game not found
    if not game_query: 
        return jsonify({"error": "Game not found"}), 404
    
    # Convert the result using the model's to_dict method
    game = game_query.to_dict()
    
    return jsonify(game)

def _validate_game_payload(payload: dict, partial: bool = False) -> tuple[dict, tuple[Response, int] | None]:
    required_fields = ['title', 'description', 'publisherId', 'categoryId']
    if not partial:
        missing_fields = [field for field in required_fields if field not in payload]
        if missing_fields:
            return {}, (jsonify({"error": f"Missing required fields: {', '.join(missing_fields)}"}), 400)

    update_data = {}

    if 'title' in payload:
        update_data['title'] = payload.get('title')
    if 'description' in payload:
        update_data['description'] = payload.get('description')
    if 'starRating' in payload or 'star_rating' in payload:
        update_data['star_rating'] = payload.get('starRating', payload.get('star_rating'))

    if 'publisherId' in payload:
        publisher = db.session.get(Publisher, payload.get('publisherId'))
        if not publisher:
            return {}, (jsonify({"error": "Publisher not found"}), 404)
        update_data['publisher_id'] = publisher.id

    if 'categoryId' in payload:
        category = db.session.get(Category, payload.get('categoryId'))
        if not category:
            return {}, (jsonify({"error": "Category not found"}), 404)
        update_data['category_id'] = category.id

    return update_data, None

@games_bp.route('/api/games', methods=['POST'])
def create_game() -> tuple[Response, int]:
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Request body must be valid JSON"}), 400

    update_data, error_response = _validate_game_payload(payload, partial=False)
    if error_response:
        return error_response

    try:
        game = Game(**update_data)
        db.session.add(game)
        db.session.commit()
        return jsonify(game.to_dict()), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to create game"}), 500

@games_bp.route('/api/games/<int:id>', methods=['PUT'])
def update_game(id: int) -> tuple[Response, int] | Response:
    game = db.session.get(Game, id)
    if not game:
        return jsonify({"error": "Game not found"}), 404

    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Request body must be valid JSON"}), 400

    update_data, error_response = _validate_game_payload(payload, partial=True)
    if error_response:
        return error_response

    try:
        for key, value in update_data.items():
            setattr(game, key, value)

        db.session.commit()
        return jsonify(game.to_dict())
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to update game"}), 500

@games_bp.route('/api/games/<int:id>', methods=['DELETE'])
def delete_game(id: int) -> tuple[Response, int]:
    game = db.session.get(Game, id)
    if not game:
        return jsonify({"error": "Game not found"}), 404

    try:
        db.session.delete(game)
        db.session.commit()
        return jsonify({"message": "Game deleted"}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to delete game"}), 500
