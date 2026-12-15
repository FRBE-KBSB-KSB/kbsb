def client_ip(request) -> str:
    ip = request.headers.get("X-Appengine-User-IP", "").strip()
    if ip:
        return ip
    return request.client.host if request.client else ""
