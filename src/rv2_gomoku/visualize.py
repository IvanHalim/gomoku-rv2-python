"""Optional Matplotlib plots and an ipywidgets explorer; core needs neither."""
from html import escape
from .coordinates import to_square, to_coord, BLACK
from .layout import Layout
from .engine import Game, Solver
from .search import SearchLimits


def plot_board(position=(), *, highlights=(), labels=True, title=None, ax=None):
    """Plot a record (numbered) or a Layout, returning the Matplotlib axes."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    if isinstance(position, Layout):
        layout, record = position, ()
    else:
        record = tuple(to_square(m) for m in position)
        layout = Layout(record)
    if ax is None:
        _, ax = plt.subplots(figsize=(7, 7))
    ax.set_facecolor('#edcf94')
    for n in range(15):
        ax.plot([0, 14], [n, n], color='#8a704a', lw=.65, zorder=0)
        ax.plot([n, n], [0, 14], color='#8a704a', lw=.65, zorder=0)
    for r in (3, 7, 11):
        for c in (3, 7, 11):
            ax.plot(c, r, '.', color='#5c4b32', ms=6, zorder=1)
    indices = {s: i+1 for i, s in enumerate(record)}
    for s, hand in layout.stones().items():
        r, c = s >> 4, s & 15
        ax.add_patch(Circle((c, r), .40, facecolor='#242a36' if hand == BLACK else '#fbfbfa', edgecolor='#444', lw=1, zorder=3))
        if labels and s in indices:
            ax.text(c, r, str(indices[s]), ha='center', va='center', color='white' if hand == BLACK else '#242a36', fontsize=9, zorder=4)
    for value in highlights:
        s = to_square(value)
        radius = .47 if layout.get_stone(s) >= 0 else .19
        ax.add_patch(Circle((s & 15, s >> 4), radius, fill=False, edgecolor='#007e87', lw=2.5, zorder=5))
    ax.set(xlim=(-.7, 14.7), ylim=(14.7, -.7), aspect='equal',
           xticks=range(15), xticklabels=list('abcdefghijklmno'), yticks=range(15), yticklabels=range(15, 0, -1))
    ax.tick_params(length=0, labeltop=True, top=True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(title or f"{'Black' if layout.hand == BLACK else 'White'} to move · {layout.count} stones", pad=25)
    return ax


def figure_rows(layout):
    """Plain records suitable for a DataFrame or display without pandas."""
    return [dict(color='Black' if f.hand == BLACK else 'White', type=f.pattern.type.name,
                 template=f.pattern.template, stones=' '.join(map(to_coord, f.moves())),
                 attack=' '.join(map(to_coord, f.gains())), defense=' '.join(map(to_coord, f.downs())),
                 rating=f.pattern.rating) for f in layout.figures]


def explorer(moves=('h8',), *, solver=None):
    """A click-to-play notebook board with suggest, auto, undo and reset.

    Constructing the widget performs no search. Searches run only on button
    clicks with a bounded Solver. Returns a VBox; display it in JupyterLab.
    """
    import ipywidgets as W
    initial = tuple(moves)
    game = Game(initial)
    solver = solver or Solver(limits=SearchLimits(6000, 1.0))
    status = W.HTML()
    hint = W.HTML(value='Click a square to play; Suggest explains the next moves.')
    buttons = []
    highlight = set()

    def refresh():
        terminal = game.layout.terminal
        for s, button in buttons:
            h = game.layout.get_stone(s)
            button.description = '●' if h == 1 else '○' if h == 0 else '·'
            button.style.button_color = '#a9e3dd' if s in highlight else '#edcf94'
            button.disabled = h >= 0 or terminal
            button.tooltip = to_coord(s)
        if terminal:
            message = 'Draw: board full.' if game.layout.winner is None else ('Black' if game.layout.winner == BLACK else 'White')+' wins.'
        else:
            message = ('Black' if game.layout.hand == BLACK else 'White')+' to move'
        status.value = '<b>'+message+'</b> · '+str(len(game.record))+' moves'

    def play(square):
        try:
            game.play(square)
            highlight.clear()
            hint.value = ''
        except ValueError as exc:
            hint.value = escape(str(exc))
        refresh()

    grid = W.GridBox(layout=W.Layout(grid_template_columns='repeat(15, 29px)', grid_gap='1px'))
    for r in range(15):
        for c in range(15):
            s = (r << 4) | c
            button = W.Button(layout=W.Layout(width='29px', height='29px', padding='0'))
            button.on_click(lambda _, square=s: play(square))
            buttons.append((s, button))
    grid.children = tuple(b for _, b in buttons)
    suggest = W.Button(description='Suggest')
    auto = W.Button(description='Play suggestion')
    undo = W.Button(description='Undo')
    reset = W.Button(description='Reset')

    def recommend(do_play=False):
        suggest.disabled = auto.disabled = True
        try:
            rec = game.suggest(solver)
            highlight.clear()
            highlight.update(rec.moves)
            hint.value = '<b>'+escape(rec.source)+'</b>: '+escape(', '.join(rec.coordinates))+'<br>'+escape(rec.explanation)
            if do_play and rec.moves:
                game.play(rec.moves[0])
                highlight.clear()
            refresh()
        except ValueError as exc:
            hint.value = escape(str(exc))
        finally:
            suggest.disabled = auto.disabled = False

    def do_undo(_):
        if game.record:
            game.undo()
        highlight.clear()
        hint.value = ''
        refresh()

    def do_reset(_):
        nonlocal game
        game = Game(initial)
        highlight.clear()
        hint.value = ''
        refresh()

    suggest.on_click(lambda _: recommend())
    auto.on_click(lambda _: recommend(True))
    undo.on_click(do_undo)
    reset.on_click(do_reset)
    refresh()
    return W.VBox([W.HTML('<b>Gomoku RV2</b> · columns a–o left to right; ranks 15–1 top to bottom'),
                   status, grid, W.HBox([suggest, auto, undo, reset]), hint])
