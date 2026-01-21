# app.py
# Osciloscópio Schneider M340 — padrão Tektronix (4 Canais)
# RUN = roll mode | PAUSE = pan + zoom livre

import threading
import tkinter as tk
from tkinter import messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, AutoMinorLocator

from drivers.schneider import leitor_clp
from cursors import CursorState, reset_cursors_visual, atualizar_medidas, toggle_cursor, toggle_cursor_y
from mouse_handlers import on_mouse_press, on_mouse_release, on_mouse_move
from drivers.schneider import leitor_clp as leitor_schneider
from drivers.rockwell import leitor_clp as leitor_rockwell


# =====================================================================
# CONSTANTES DO INSTRUMENTO
# =====================================================================
N_DIVS = 10
SUB_DIVS = 5
JANELA_OSC = 5000
CH_COLORS = ["#0099FF", "#FF9900", "#33CC33", "#CC33CC"]

# =====================================================================
# VARIÁVEIS GLOBAIS
# =====================================================================
running = False
stop_event = threading.Event()
leitor_thread = None

buffers = {}
linhas = {}

pan_state = {"active": False, "start_x": None, "xlim_start": None}
cursor_state = CursorState()


# =====================================================================
# UTILS
# =====================================================================
def get_float(entry, default):
    try:
        return float(entry.get())
    except:
        return default

def criar_entry(frame, label, default="", width=30):
    tk.Label(frame, text=label).pack(anchor="w")
    e = tk.Entry(frame, width=width)
    if default:
        e.insert(0, default)
    e.pack(anchor="w")
    return e

def criar_botao(frame, texto, comando):
    tk.Button(frame, text=texto, width=20, command=comando).pack(pady=5)

def criar_cursor_check(frame, texto, var, nome):
    tk.Checkbutton(
        frame,
        text=texto,
        variable=var,
        command=lambda: toggle_cursor(
            nome, cursor_state, ax, canvas,
            running, cursor_var_a, cursor_var_b, medidas_text
        )
    ).pack(anchor="w")

def criar_cursor_y_check(frame, texto, var, nome):
    tk.Checkbutton(
        frame,
        text=texto,
        variable=var,
        command=lambda: toggle_cursor_y(
            nome,
            cursor_state,
            ax,
            canvas,
            running,
            cursor_var_ya,
            cursor_var_yb,
            medidas_text
        )
    ).pack(anchor="w")


# =====================================================================
# START / PAUSE
# =====================================================================
def start():
    global running, leitor_thread, buffers, linhas
    global texto_intervalo, medidas_text

    print("▶ START – Nova aquisição")

    stop_event.set()
    if leitor_thread and leitor_thread.is_alive():
        leitor_thread.join(timeout=0.5)

    stop_event.clear()
    running = False
    pan_state["active"] = False
    reset_cursors_visual(cursor_state)

    buffers.clear()
    linhas.clear()

    ax.clear()
    ax.set_facecolor("#F7F7F7")
    ax.grid(which="major", color="#BFBFBF", linewidth=0.9)
    ax.grid(which="minor", color="#E5E5E5", linestyle="--", linewidth=0.5)
    ax.minorticks_on()

    # ==================================================
    # TEXTOS INICIAIS (OBRIGATÓRIO)
    # ==================================================
    texto_intervalo = ax.text(
        0.98, 0.02, "",
        transform=ax.transAxes,
        fontsize=11,
        ha="right",
        va="bottom"
    )

    medidas_text = ax.text(
        0.98, 0.02, "",
        transform=ax.transAxes,
        fontsize=11,
        ha="right",
        va="bottom",
        bbox=dict(
            facecolor="white",
            edgecolor="#CCCCCC",
            boxstyle="round,pad=0.4"
        )
    )

    tags = []
    protocolo = protocolo_var.get()

    if protocolo == "SCHNEIDER":
        for entry_mw, tipo_var in canal_entries:
            mw = entry_mw.get().strip()
            tipo = tipo_var.get()

            if not mw:
                continue

            if not mw.isdigit():
                messagebox.showerror("Erro", f"Endereço MW inválido: {mw}")
                return

            tag = f"MW{mw}:{tipo}"
            tags.append(tag)
            buffers[tag] = []

    else:  # ROCKWELL
        for row in rockwell_entries:
            entry = row.winfo_children()[1]  # Entry da TAG
            tag = entry.get().strip()

            if not tag:
                continue

            tags.append(tag)
            buffers[tag] = []



    if not tags:
        messagebox.showerror("Erro", "Nenhum canal configurado.")
        return

    intervalo = get_float(entry_intervalo_aq, 0.05)
    ip = entry_ip.get().strip()

    if protocolo_var.get() == "SCHNEIDER":
        leitor = leitor_schneider
    else:
        leitor = leitor_rockwell

    leitor_thread = threading.Thread(
        target=leitor,
        args=(ip, tags, intervalo, buffers, stop_event),
        daemon=True
    )

    leitor_thread.start()

    running = True

    protocolo = protocolo_var.get()
    print(f"Protocolo selecionado: {protocolo}")

def pause():
    global running
    running = False
    atualizar_medidas(cursor_state, cursor_var_a, cursor_var_b, medidas_text)
    canvas.draw_idle()





# =====================================================================
# Atualizar canais por protocolo
# =====================================================================
def atualizar_canais_por_protocolo(*args):
    protocolo = protocolo_var.get()

    if protocolo == "SCHNEIDER":
        for row in rockwell_entries:
            row.pack_forget()

        for entry_mw, _ in canal_entries:
            entry_mw.master.pack(
                anchor="w",
                pady=2,
                before=label_intervalo_aq
            )

    else:  # ROCKWELL
        for entry_mw, _ in canal_entries:
            entry_mw.master.pack_forget()

        for row in rockwell_entries:
            row.pack(
                anchor="w",
                pady=2,
                before=label_intervalo_aq
            )

    protocolo = protocolo_var.get()

    if protocolo == "SCHNEIDER":
        # Esconder Rockwell
        for row in rockwell_entries:
            row.pack_forget()

        # Mostrar Schneider ANTES do Δt
        for entry_mw, _ in canal_entries:
            entry_mw.master.pack(
                anchor="w",
                pady=2,
                before=label_intervalo_aq
            )

    else:  # ROCKWELL
        # Esconder Schneider
        for entry_mw, _ in canal_entries:
            entry_mw.master.pack_forget()

        # Mostrar Rockwell ANTES do Δt
        for row in rockwell_entries:
            row.pack(
                anchor="w",
                pady=2,
                before=label_intervalo_aq
            )

# =====================================================================
# UI
# =====================================================================
root = tk.Tk()
root.geometry("1500x860")
root.title("Osciloscópio")

protocolo_var = tk.StringVar(value="SCHNEIDER")
protocolo_var.trace_add("write", atualizar_canais_por_protocolo)

time_mode = tk.StringVar(master=root, value="ROLL")
cursor_var_a  = tk.BooleanVar(master=root, value=False)
cursor_var_b  = tk.BooleanVar(master=root, value=False)
cursor_var_ya = tk.BooleanVar(master=root, value=False)
cursor_var_yb = tk.BooleanVar(master=root, value=False)


frame = tk.Frame(root, padx=10, pady=10)
frame.pack(side=tk.LEFT, fill=tk.Y)

entry_ip = criar_entry(frame, "IP CLP:", "172.25.217.127")

tk.Label(frame, text="\n Protocolo:").pack(anchor="w")

tk.Radiobutton(
    frame,
    text="Schneider (Modbus TCP)",
    variable=protocolo_var,
    value="SCHNEIDER"
).pack(anchor="w")

tk.Radiobutton(
    frame,
    text="Rockwell (EtherNet/IP)",
    variable=protocolo_var,
    value="ROCKWELL",
).pack(anchor="w")

label_canais = tk.Label(frame, text="Variáveis", font=("Segoe UI", 10, "bold"))
label_canais.pack(anchor="w", pady=(10, 2))

canal_entries = []

for i in range(4):
    row = tk.Frame(frame)
    row.pack(anchor="w", pady=2)

    tk.Label(row, text=f"CH{i+1} %MW").pack(side=tk.LEFT)

    entry_mw = tk.Entry(row, width=6)
    entry_mw.pack(side=tk.LEFT, padx=(2, 6))

    tipo_var = tk.StringVar(value="UINT")
    tk.OptionMenu(row, tipo_var, "INT", "UINT").pack(side=tk.LEFT)

    canal_entries.append((entry_mw, tipo_var))

rockwell_entries = []

for i in range(4):
    row = tk.Frame(frame)
    row.is_rockwell = True     
    row.pack(anchor="w", pady=2)

    lbl = tk.Label(row, text=f"CH{i+1} TAG")
    lbl.pack(side=tk.LEFT)

    entry_tag = tk.Entry(row, width=20)
    entry_tag.pack(side=tk.LEFT, padx=5)

    row.pack_forget()  # <<< OCULTO NO INÍCIO

    rockwell_entries.append(row)



label_intervalo_aq = tk.Label(frame, text="Δt aquisição (s):")
label_intervalo_aq.pack(anchor="w")

entry_intervalo_aq = tk.Entry(frame, width=10)
entry_intervalo_aq.insert(0, "0.05")
entry_intervalo_aq.pack(anchor="w")

entry_tempo_div = criar_entry(frame, "Time / Div (s):", "0.5", 10)

atualizar_canais_por_protocolo()
# ==================================================
# MODO DO TEMPO (ROLL / AUTO SCALE)
# ==================================================
tk.Label(frame, text="Modo do Tempo:").pack(anchor="w", pady=(8, 0))

tk.Radiobutton(
    frame,
    text="Roll (Time / Div)",
    variable=time_mode,
    value="ROLL"
).pack(anchor="w")

tk.Radiobutton(
    frame,
    text="Auto Scale",
    variable=time_mode,
    value="AUTO"
).pack(anchor="w")


criar_botao(frame, "START", start)
criar_botao(frame, "PAUSE", pause)

# Cursores
tk.Label(frame, text="\n Cursores: \n").pack(anchor="w")

# Cursores X
criar_cursor_check(frame, "Cursor A", cursor_var_a, "A")
criar_cursor_check(frame, "Cursor B", cursor_var_b, "B")

# Cursores Y
criar_cursor_y_check(frame, "Cursor YA (Y)", cursor_var_ya, "YA")
criar_cursor_y_check(frame, "Cursor YB (Y)", cursor_var_yb, "YB")


# =====================================================================
# ZOOM COM SCROLL — SOMENTE EM PAUSE
# =====================================================================
def on_scroll_pause(event):
    if running:
        return

    if event.inaxes != ax or event.xdata is None:
        return

    x_min, x_max = ax.get_xlim()
    width = x_max - x_min
    if width <= 0:
        return

    center = event.xdata
    zoom = 0.8 if event.button == "up" else 1 / 0.8
    new_width = width * zoom

    ax.set_xlim(center - new_width / 2, center + new_width / 2)

    atualizar_medidas(
        cursor_state,
        cursor_var_a,
        cursor_var_b,
        medidas_text
    )

    canvas.draw_idle()

# =====================================================================
# PLOT
# =====================================================================
fig, ax = plt.subplots(figsize=(10, 6))
canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

canvas.mpl_connect("button_press_event",
    lambda e: on_mouse_press(e, ax, running, cursor_state, pan_state))
canvas.mpl_connect("button_release_event",
    lambda e: on_mouse_release(e, cursor_state, pan_state))
canvas.mpl_connect("motion_notify_event",
    lambda e: on_mouse_move(
        e, ax, canvas, running, cursor_state, pan_state,
        lambda: atualizar_medidas(cursor_state, cursor_var_a, cursor_var_b, medidas_text)
    ))

canvas.mpl_connect("scroll_event", on_scroll_pause)



# =====================================================================
# UPDATE GRAPH
# =====================================================================
def update_graph():
    if running and buffers:
        intervalo = get_float(entry_intervalo_aq, 0.05)
        tempo_div = get_float(entry_tempo_div, 0.5)

        t_max = 0.0

        for i, tag in enumerate(buffers):
            janela = buffers[tag][-JANELA_OSC:]

            tempo = [p[0] for p in janela]
            valores = [p[1] for p in janela]

            if tempo:
                t0 = tempo[0]
                tempo = [t - t0 for t in tempo]
                t_max = max(t_max, tempo[-1])

            if tag not in linhas:
                linhas[tag], = ax.plot([], [], color=CH_COLORS[i], label=tag)

            linhas[tag].set_data(tempo, valores)



        # ==================================================
        # EIXO X — ROLL ou AUTO SCALE
        # ==================================================
        if time_mode.get() == "ROLL":
            janela_tempo = tempo_div * N_DIVS

            if t_max > janela_tempo:
                x_min = t_max - janela_tempo
                x_max = t_max
            else:
                x_min = 0.0
                x_max = janela_tempo

            # Grid Tektronix fixo
            major_ticks = [x_min + i * tempo_div for i in range(N_DIVS + 1)]
            sub = tempo_div / SUB_DIVS
            minor_ticks = [
                major_ticks[i] + j * sub
                for i in range(N_DIVS)
                for j in range(1, SUB_DIVS)
            ]

            ax.set_xticks(major_ticks)
            ax.set_xticks(minor_ticks, minor=True)

        else:  # AUTO SCALE
            x_min = 0.0
            x_max = max(t_max, tempo_div * N_DIVS * 0.2)

            ax.xaxis.set_major_locator(MaxNLocator(8))
            ax.xaxis.set_minor_locator(AutoMinorLocator(4))

        ax.set_xlim(x_min, x_max)



        ax.relim()
        ax.autoscale_view(scalex=False, scaley=True)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18))
        canvas.draw()

    root.after(50, update_graph)

update_graph()
root.mainloop()