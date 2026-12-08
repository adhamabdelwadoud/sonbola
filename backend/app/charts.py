"""Plain-dict Plotly figures in the Alwafra brand style (no plotly import needed on the server)."""
CORAL, CHARCOAL = "#F0583C", "#36383A"
COLORWAY = [CORAL, CHARCOAL, "#F6806A", "#8E9193", "#B03520", "#FBA999", "#6B6E70", "#FFD0C4"]


def _layout(**extra) -> dict:
    base = {
        "colorway": COLORWAY, "margin": {"l": 48, "r": 16, "t": 16, "b": 40},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "IBM Plex Sans Arabic, Cairo, sans-serif"},
        "xaxis": {"gridcolor": "rgba(142,145,147,.2)", "automargin": True},
        "yaxis": {"gridcolor": "rgba(142,145,147,.2)", "automargin": True},
        "legend": {"orientation": "h"},
    }
    base.update(extra)
    return base


def block(title: str, data: list, layout: dict) -> dict:
    return {"type": "chart", "title": title, "figure": {"data": data, "layout": layout}}


def line(title, x, y, name="") -> dict:
    return block(title, [{"type": "scatter", "mode": "lines+markers", "x": x, "y": y, "name": name,
                          "line": {"color": CORAL, "width": 3}, "marker": {"size": 6}}], _layout())


def bar(title, labels, values, horizontal=True, name="", color=CORAL) -> dict:
    if horizontal:
        d = [{"type": "bar", "orientation": "h", "y": labels[::-1], "x": values[::-1], "name": name, "marker": {"color": color}}]
        lay = _layout(margin={"l": 110, "r": 16, "t": 16, "b": 40})
    else:
        d = [{"type": "bar", "x": labels, "y": values, "name": name, "marker": {"color": color}}]
        lay = _layout()
    return block(title, d, lay)


def pie(title, labels, values) -> dict:
    return block(title, [{"type": "pie", "labels": labels, "values": values, "hole": 0.5,
                          "marker": {"colors": COLORWAY}, "textinfo": "percent"}],
                 _layout(margin={"l": 8, "r": 8, "t": 8, "b": 8}))


def multi_line(title, x, series: dict) -> dict:
    data = [{"type": "scatter", "mode": "lines+markers", "x": x, "y": y, "name": n,
             "line": {"color": COLORWAY[i % len(COLORWAY)], "width": 3}} for i, (n, y) in enumerate(series.items())]
    return block(title, data, _layout())
