from auth_manager.utils.auth_register import AuthApi, AuthApiGroup, auth_register


def register_permissions():
    """註冊此 Feature 的權限群組與 API。"""
    api_group = AuthApiGroup("d300_reader", "d300 讀取")
    api_group.addApi(AuthApi("d300_reader", "status", ["list"]))
    auth_register.register(api_group)
