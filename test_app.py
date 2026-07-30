from fastapi.testclient import TestClient
from main import app, score_complementary_product, generate_recommendations, Product

client = TestClient(app)

def test_scoring_logic():
    base = Product(
        id="base1",
        category="top",
        color="black",
        tags=["casual", "cotton"],
        style="modern"
    )
    cand1 = Product(
        id="cand1",
        category="bottom",
        color="blue",
        tags=["casual", "denim"],
        style="modern"
    )
    cand2 = Product(
        id="cand2",
        category="top",
        color="red",
        tags=["formal"],
        style="classic"
    )
    
    score1 = score_complementary_product(base, cand1)
    # Complementary category: +35, Tag overlap ('casual'): +10, Neutral color ('black'): +15, Style match ('modern'): +20 = 80
    assert score1 == 80.0
    
    score2 = score_complementary_product(base, cand2)
    # Same category: +5, Tag overlap: 0, Colors (black is neutral): +15, Style match: 0 = 20
    assert score2 == 20.0

def test_generate_recommendations_endpoint():
    payload = {
        "base_product_id": "p1",
        "store_inventory": [
            {
                "id": "p1",
                "title": "Black Cotton Shirt",
                "tags": ["casual", "cotton"],
                "category": "top",
                "color": "black",
                "style": "streetwear"
            },
            {
                "id": "p2",
                "title": "Blue Denim Pants",
                "tags": ["casual", "denim"],
                "category": "bottom",
                "color": "blue",
                "style": "streetwear"
            },
            {
                "id": "p3",
                "title": "White Sneakers",
                "tags": ["shoes", "casual"],
                "category": "shoes",
                "color": "white",
                "style": "streetwear"
            },
            {
                "id": "p4",
                "title": "Leather Belt",
                "tags": ["accessory"],
                "category": "accessory",
                "color": "black",
                "style": "streetwear"
            },
            {
                "id": "p5",
                "title": "Red Hoodie",
                "tags": ["winter"],
                "category": "top",
                "color": "red",
                "style": "vintage"
            }
        ]
    }
    
    response = client.post("/api/recommend", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "recommended_product_ids" in data
    recommended = data["recommended_product_ids"]
    assert len(recommended) == 3
    assert recommended == ["p2", "p3", "p4"]

def test_missing_base_product_400():
    payload = {
        "base_product_id": "non_existent",
        "store_inventory": [
            {"id": "p1", "title": "Item 1", "tags": ["tag1"]}
        ]
    }
    response = client.post("/api/recommend", json=payload)
    assert response.status_code == 400
    assert "not found in store inventory" in response.json()["detail"]

def test_invalid_payload_400():
    payload = {
        "invalid_field": 123
    }
    response = client.post("/api/recommend", json=payload)
    assert response.status_code == 400

if __name__ == "__main__":
    test_scoring_logic()
    test_generate_recommendations_endpoint()
    test_missing_base_product_400()
    test_invalid_payload_400()
    print("All tests passed successfully!")
