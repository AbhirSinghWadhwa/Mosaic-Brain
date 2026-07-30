from typing import List, Optional, Any, Dict
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


app = FastAPI(
    title="Shopify Recommendation Engine API",
    description="High-performance microservice for computing complementary product recommendations.",
    version="1.0.0"
)


class Product(BaseModel):
    id: str = Field(..., description="Unique ID of the product")
    title: Optional[str] = Field(None, description="Product title")
    tags: Optional[List[str]] = Field(default_factory=list, description="Product tags")
    category: Optional[str] = Field(None, description="Product category")
    type: Optional[str] = Field(None, description="Product type")
    color: Optional[str] = Field(None, description="Product color")
    style: Optional[str] = Field(None, description="Product style")
    vibe: Optional[str] = Field(None, description="Product vibe")
    brand: Optional[str] = Field(None, description="Product brand")

    class Config:
        extra = "allow"


class RecommendationRequest(BaseModel):
    base_product_id: str = Field(..., description="The ID of the item the shopper is looking at")
    store_inventory: List[Product] = Field(..., description="List of available products in the merchant's store")


class RecommendationResponse(BaseModel):
    recommended_product_ids: List[str] = Field(..., description="Array of exactly 3 recommended product IDs")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Map schema/validation errors to HTTP 400 Bad Request.
    """
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": "Invalid request payload", "errors": exc.errors()}
    )


COMPLEMENTARY_MAP: Dict[str, List[str]] = {
    "top": ["bottom", "outerwear", "shoes", "accessory", "pants", "skirt"],
    "bottom": ["top", "outerwear", "shoes", "accessory", "shirt", "blouse"],
    "pants": ["top", "outerwear", "shoes", "accessory", "shirt", "blouse"],
    "skirt": ["top", "outerwear", "shoes", "accessory", "shirt", "blouse"],
    "dress": ["outerwear", "shoes", "accessory", "jacket"],
    "outerwear": ["top", "bottom", "shoes", "accessory", "pants"],
    "shoes": ["top", "bottom", "dress", "outerwear", "accessory"],
    "accessory": ["top", "bottom", "dress", "outerwear", "shoes"]
}

NEUTRALS = {"black", "white", "grey", "gray", "beige", "navy", "cream", "off-white", "tan"}


def score_complementary_product(base_product: Product, candidate: Product) -> float:
    """
    Calculates a recommendation score for a candidate product based on how well
    it complements the base product across category type, tag similarity, color harmony, and style.
    """
    score = 0.0

    # 1. Category Complementarity Scoring
    base_category = (base_product.category or base_product.type or "").lower()
    candidate_category = (candidate.category or candidate.type or "").lower()

    complements = COMPLEMENTARY_MAP.get(base_category, [])
    if candidate_category in complements:
        score += 35.0  # High priority for complementary item categories
    elif base_category and candidate_category and base_category == candidate_category:
        score += 5.0  # Minimal bonus for same category (e.g. alternative option)

    # 2. Tag Similarity & Keyword Overlap
    base_tags = [str(t).lower() for t in (base_product.tags or [])]
    candidate_tags = [str(t).lower() for t in (candidate.tags or [])]

    if base_tags and candidate_tags:
        matching_tags = [tag for tag in candidate_tags if tag in base_tags]
        score += len(matching_tags) * 10.0

    # 3. Color Harmony & Complementarity
    base_color = (base_product.color or "").lower()
    candidate_color = (candidate.color or "").lower()

    if base_color and candidate_color:
        if base_color in NEUTRALS or candidate_color in NEUTRALS:
            score += 15.0  # Neutral colors pair well with almost anything
        elif base_color == candidate_color:
            score += 10.0  # Monochromatic pairing
        else:
            score += 5.0  # Contrast color pairing

    # 4. Style & Aesthetic Alignment
    base_style = (base_product.style or base_product.vibe or base_product.brand or "").lower()
    candidate_style = (candidate.style or candidate.vibe or candidate.brand or "").lower()

    if base_style and candidate_style and base_style == candidate_style:
        score += 20.0

    return score


def generate_recommendations(base_product: Product, store_inventory: List[Product]) -> List[str]:
    """
    Pure standalone function that extracts and returns top 3 recommended product IDs
    that complement the base product from store inventory.
    """
    if not base_product or not store_inventory:
        return []

    base_id = base_product.id

    # Filter out the base product itself
    candidates = [item for item in store_inventory if item and item.id != base_id]

    # Score each candidate product against the base product
    scored_candidates = [
        {"id": item.id, "score": score_complementary_product(base_product, item)}
        for item in candidates
    ]

    # Sort candidates by recommendation score descending
    scored_candidates.sort(key=lambda x: x["score"], reverse=True)

    # Select top candidate IDs
    recommended_ids = [item["id"] for item in scored_candidates[:3]]

    # Ensure exactly 3 IDs are returned if inventory contains enough candidates
    if len(recommended_ids) < 3 and len(candidates) >= 3:
        for item in candidates:
            if item.id not in recommended_ids:
                recommended_ids.append(item.id)
                if len(recommended_ids) == 3:
                    break

    return recommended_ids


@app.post(
    "/api/recommend",
    response_model=RecommendationResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate complementary product recommendations"
)
async def get_recommendations(payload: RecommendationRequest):
    """
    Generate top 3 complementary product recommendations based on a target product ID
    and the current merchant store inventory.
    """
    try:
        # Validate that store inventory is provided
        if not payload.store_inventory:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="store_inventory cannot be empty."
            )

        # Locate base product in store inventory
        base_product = next(
            (item for item in payload.store_inventory if str(item.id) == str(payload.base_product_id)),
            None
        )

        if not base_product:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Base product ID '{payload.base_product_id}' not found in store inventory."
            )

        # Execute recommendation algorithm
        recommended_ids = generate_recommendations(base_product, payload.store_inventory)

        return RecommendationResponse(recommended_product_ids=recommended_ids)

    except HTTPException:
        raise
    except Exception as e:
        # Wrap unexpected algorithm or processing failures in HTTP 500
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Recommendation algorithm failure: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
