from rest_framework.response import Response
from rest_framework.viewsets import ViewSet


class StatusViewSet(ViewSet):
    """提供最小 API，確認 Feature backend 已載入。"""

    def list(self, request):
        return Response({"name": "d300_reader", "status": "ok"})
