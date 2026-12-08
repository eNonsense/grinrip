"""Faux xfconf-query en mémoire, pour tester sans toucher aux réglages Xfce réels."""


class FakeXfconfQuery:
    """Imite les options -c, -p, -n, -t, -s et -r de xfconf-query."""

    def __init__(self, values: dict[tuple[str, str], str] | None = None) -> None:
        self.values = dict(values or {})
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> tuple[int, str]:
        self.calls.append(args)
        options = self._parse(args[1:])
        key = (options["-c"], options["-p"])
        if "-r" in args:
            self.values.pop(key, None)
            return 0, ""
        if "-s" in options:
            self.values[key] = options["-s"]
            return 0, ""
        if key in self.values:
            return 0, self.values[key] + "\n"
        return 1, ""

    @staticmethod
    def _parse(args: list[str]) -> dict[str, str]:
        """Associe chaque option à sa valeur ; -n et -r n'en ont pas."""
        options: dict[str, str] = {}
        remaining = iter(args)
        for option in remaining:
            options[option] = "" if option in ("-n", "-r") else next(remaining)
        return options
