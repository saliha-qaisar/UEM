from rest_framework.renderers import JSONRenderer


class Response(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        if isinstance(data, dict) and "detail" in data:
            data["details"] = data.pop("detail")
        return super().render(data, accepted_media_type, renderer_context)
