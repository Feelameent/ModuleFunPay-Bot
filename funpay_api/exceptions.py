class FunPayError(Exception):
    pass


class AuthenticationError(FunPayError):
    pass


class RequestError(FunPayError):
    pass


class OfferSlotLimitError(RequestError):
    pass


class RefundRefused(RequestError):
    """FunPay has answered «no»: asking again changes nothing."""


class RequestCancelled(RequestError):
    pass


class AccountBannedError(FunPayError):
    pass


class ProxyError(FunPayError):
    pass
