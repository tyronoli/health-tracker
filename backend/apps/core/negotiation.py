from collections.abc import Iterable

from rest_framework.exceptions import NotFound
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.parsers import BaseParser
from rest_framework.renderers import BaseRenderer
from rest_framework.request import Request


class IgnoreClientContentNegotiation(BaseContentNegotiation):
    """Ignore the browser's Accept header.

    Without this, DRF answers 406 to `<img>` tags (Accept: image/png), because our only
    renderer is JSON. Used only by views that return a file. Errors are still JSON.
    """

    def select_parser(
        self, request: Request, parsers: Iterable[BaseParser]
    ) -> BaseParser | None:
        parser_list = list(parsers)
        return parser_list[0] if parser_list else None

    def select_renderer(
        self,
        request: Request,
        renderers: Iterable[BaseRenderer],
        format_suffix: str | None = None,
    ) -> tuple[BaseRenderer, str]:
        renderer_list = list(renderers)
        if not renderer_list:
            raise NotFound("No renderer available.")
        renderer = renderer_list[0]
        return renderer, renderer.media_type
