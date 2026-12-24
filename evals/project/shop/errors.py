class ShopError(Exception):
    """Base for everything this package raises."""


class NotFound(ShopError):
    pass


class NotAllowed(ShopError):
    pass
