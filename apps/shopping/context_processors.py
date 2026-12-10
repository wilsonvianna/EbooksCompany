def shopping_counts(request):
    user = request.user
    if not user.is_authenticated:
        return {"cart_item_count": 0, "favorite_item_count": 0}

    return {
        "cart_item_count": user.cart_items.filter(ebook__is_active=True).count(),
        "favorite_item_count": user.favorites.filter(ebook__is_active=True).count(),
    }
