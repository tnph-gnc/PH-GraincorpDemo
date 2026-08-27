import unittest
import json
from typing import Dict, List, Any, Optional
from flask import Flask, Response
from models import Game, Publisher, Category, db, init_db
from routes.games import games_bp

class TestGamesRoutes(unittest.TestCase):
    # Test data as complete objects
    TEST_DATA: Dict[str, Any] = {
        "publishers": [
            {"name": "DevGames Inc"},
            {"name": "Scrum Masters"}
        ],
        "categories": [
            {"name": "Strategy"},
            {"name": "Card Game"}
        ],
        "games": [
            {
                "title": "Pipeline Panic",
                "description": "Build your DevOps pipeline before chaos ensues",
                "publisher_index": 0,
                "category_index": 0,
                "star_rating": 4.5
            },
            {
                "title": "Agile Adventures",
                "description": "Navigate your team through sprints and releases",
                "publisher_index": 1,
                "category_index": 1,
                "star_rating": 4.2
            }
        ]
    }
    
    # API paths
    GAMES_API_PATH: str = '/api/games'

    def setUp(self) -> None:
        """Set up test database and seed data"""
        # Create a fresh Flask app for testing
        self.app = Flask(__name__)
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
        
        # Register the games blueprint
        self.app.register_blueprint(games_bp)
        
        # Initialize the test client
        self.client = self.app.test_client()
        
        # Initialize in-memory database for testing
        init_db(self.app, testing=True)
        
        # Create tables and seed data
        with self.app.app_context():
            db.create_all()
            self._seed_test_data()

    def tearDown(self) -> None:
        """Clean up test database and ensure proper connection closure"""
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def _seed_test_data(self) -> None:
        """Helper method to seed test data"""
        # Create test publishers
        publishers = [
            Publisher(**publisher_data) for publisher_data in self.TEST_DATA["publishers"]
        ]
        db.session.add_all(publishers)
        
        # Create test categories
        categories = [
            Category(**category_data) for category_data in self.TEST_DATA["categories"]
        ]
        db.session.add_all(categories)
        
        # Commit to get IDs
        db.session.commit()
        
        # Create test games
        games = []
        for game_data in self.TEST_DATA["games"]:
            game_dict = game_data.copy()
            publisher_index = game_dict.pop("publisher_index")
            category_index = game_dict.pop("category_index")
            
            games.append(Game(
                **game_dict,
                publisher=publishers[publisher_index],
                category=categories[category_index]
            ))
            
        db.session.add_all(games)
        db.session.commit()

    def _get_response_data(self, response: Response) -> Any:
        """Helper method to parse response data"""
        return json.loads(response.data)

    def _get_seed_reference_ids(self) -> Dict[str, int]:
        """Helper method to get seeded publisher and category IDs"""
        with self.app.app_context():
            publisher = Publisher.query.first()
            category = Category.query.first()

            if publisher is None or category is None:
                raise AssertionError("Seed data missing")

            return {"publisher_id": publisher.id, "category_id": category.id}

    def test_get_games_success(self) -> None:
        """Test successful retrieval of multiple games"""
        # Act
        response = self.client.get(self.GAMES_API_PATH)
        data = self._get_response_data(response)
        
        # Assert
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data), len(self.TEST_DATA["games"]))
        
        # Verify all games using loop instead of manual testing
        for i, game_data in enumerate(data):
            test_game = self.TEST_DATA["games"][i]
            test_publisher = self.TEST_DATA["publishers"][test_game["publisher_index"]]
            test_category = self.TEST_DATA["categories"][test_game["category_index"]]
            
            self.assertEqual(game_data['title'], test_game["title"])
            self.assertEqual(game_data['publisher']['name'], test_publisher["name"])
            self.assertEqual(game_data['category']['name'], test_category["name"])
            self.assertEqual(game_data['starRating'], test_game["star_rating"])

    def test_get_games_structure(self) -> None:
        """Test the response structure for games"""
        # Act
        response = self.client.get(self.GAMES_API_PATH)
        data = self._get_response_data(response)
        
        # Assert
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), len(self.TEST_DATA["games"]))
        
        required_fields = ['id', 'title', 'description', 'publisher', 'category', 'starRating']
        for field in required_fields:
            self.assertIn(field, data[0])

    def test_get_game_by_id_success(self) -> None:
        """Test successful retrieval of a single game by ID"""
        # Get the first game's ID from the list endpoint
        response = self.client.get(self.GAMES_API_PATH)
        games = self._get_response_data(response)
        game_id = games[0]['id']
        
        # Act
        response = self.client.get(f'{self.GAMES_API_PATH}/{game_id}')
        data = self._get_response_data(response)
        
        # Assert
        first_game = self.TEST_DATA["games"][0]
        first_publisher = self.TEST_DATA["publishers"][first_game["publisher_index"]]
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['title'], first_game["title"])
        self.assertEqual(data['publisher']['name'], first_publisher["name"])
        
    def test_get_game_by_id_not_found(self) -> None:
        """Test retrieval of a non-existent game by ID"""
        # Act
        response = self.client.get(f'{self.GAMES_API_PATH}/999')
        data = self._get_response_data(response)
        
        # Assert
        self.assertEqual(response.status_code, 404)
        self.assertEqual(data['error'], "Game not found")

    def test_create_game_success(self) -> None:
        """Test successful creation of a game"""
        references = self._get_seed_reference_ids()
        payload = {
            "title": "Test Driven Dungeon",
            "description": "Ship features with tests before the monsters appear",
            "publisherId": references["publisher_id"],
            "categoryId": references["category_id"],
            "starRating": 4.8
        }

        response = self.client.post(self.GAMES_API_PATH, json=payload)
        data = self._get_response_data(response)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(data["title"], payload["title"])
        self.assertEqual(data["publisher"]["id"], payload["publisherId"])
        self.assertEqual(data["category"]["id"], payload["categoryId"])
        self.assertEqual(data["starRating"], payload["starRating"])

    def test_create_game_missing_required_fields(self) -> None:
        """Test creation failure when required fields are missing"""
        response = self.client.post(self.GAMES_API_PATH, json={"title": "Incomplete"})
        data = self._get_response_data(response)

        self.assertEqual(response.status_code, 400)
        self.assertIn("Missing required fields", data["error"])

    def test_create_game_publisher_not_found(self) -> None:
        """Test creation failure when publisher does not exist"""
        references = self._get_seed_reference_ids()
        response = self.client.post(self.GAMES_API_PATH, json={
            "title": "Missing Publisher",
            "description": "A game with a reference to a missing publisher",
            "publisherId": 9999,
            "categoryId": references["category_id"]
        })
        data = self._get_response_data(response)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(data["error"], "Publisher not found")

    def test_update_game_success(self) -> None:
        """Test successful update of an existing game"""
        response = self.client.get(self.GAMES_API_PATH)
        game_id = self._get_response_data(response)[0]["id"]

        payload = {
            "title": "Pipeline Panic Deluxe",
            "starRating": 4.9
        }

        update_response = self.client.put(f"{self.GAMES_API_PATH}/{game_id}", json=payload)
        updated = self._get_response_data(update_response)

        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(updated["id"], game_id)
        self.assertEqual(updated["title"], payload["title"])
        self.assertEqual(updated["starRating"], payload["starRating"])

    def test_update_game_not_found(self) -> None:
        """Test update failure for non-existent game"""
        response = self.client.put(
            f"{self.GAMES_API_PATH}/999",
            json={"title": "Ghost Release"}
        )
        data = self._get_response_data(response)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(data["error"], "Game not found")

    def test_update_game_category_not_found(self) -> None:
        """Test update failure when category does not exist"""
        response = self.client.get(self.GAMES_API_PATH)
        game_id = self._get_response_data(response)[0]["id"]

        update_response = self.client.put(
            f"{self.GAMES_API_PATH}/{game_id}",
            json={"categoryId": 9999}
        )
        data = self._get_response_data(update_response)

        self.assertEqual(update_response.status_code, 404)
        self.assertEqual(data["error"], "Category not found")

    def test_delete_game_success(self) -> None:
        """Test successful deletion of a game"""
        response = self.client.get(self.GAMES_API_PATH)
        game_id = self._get_response_data(response)[0]["id"]

        delete_response = self.client.delete(f"{self.GAMES_API_PATH}/{game_id}")
        delete_data = self._get_response_data(delete_response)
        get_response = self.client.get(f"{self.GAMES_API_PATH}/{game_id}")

        self.assertEqual(delete_response.status_code, 200)
        self.assertEqual(delete_data["message"], "Game deleted")
        self.assertEqual(get_response.status_code, 404)

    def test_delete_game_not_found(self) -> None:
        """Test deletion failure for non-existent game"""
        response = self.client.delete(f"{self.GAMES_API_PATH}/999")
        data = self._get_response_data(response)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(data["error"], "Game not found")

if __name__ == '__main__':
    unittest.main()