import math
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
from datetime import datetime
import os

# ---------------------------------------------------------------------------
# CONSTANTES DE DIMENSIONAMENTO DECLARADAS
# ---------------------------------------------------------------------------
# Coeficiente de Manning para seção circular com lâmina a 2/3 do diâmetro,
# conforme NBR 10844 item 5.4. Q = (K/n) . D^(8/3) . S^(1/2), com Q em m3/s,
# D em m e S adimensional. Seção plena corresponderia a K = 0,3117.
K_SECAO_2_3 = 0.24427


class VazaoTelhadoApp:
    def __init__(self, root):  # <--- Add 'root' here
        self.root = root       # <--- Good practice to save it
        self.root.title("Dimensionamento Pluvial - 3 Casos de Chuva (NBR 10844) + Fachadas")
        self.root.geometry("1320x1020")
        self.root.configure(bg='#f0f0f0')

        # ====== ESTILOS ======
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.style.configure('TFrame', background='#f0f0f0')
        self.style.configure('TLabel', background='#f0f0f0', font=('Arial', 10))
        self.style.configure('TButton', font=('Arial', 10, 'bold'))
        self.style.configure('Header.TLabel', font=('Arial', 11, 'bold'), foreground='#2c3e50')
        self.style.configure('Title.TLabel', font=('Arial', 14, 'bold'), foreground='#2c3e50')
        self.style.configure('Obs.TLabel', font=('Arial', 9), foreground='#666666')
        self.style.configure("Treeview.Heading", font=('Arial', 10, 'bold'))

        # ====== ESTRUTURA ======
        self.telhados = []        # lista de dicts
        self.fachadas = []        # lista de dicts
        self.elementos = []       # Calha / Condutor Vertical / Condutor Horizontal
        self.telhado_id_counter = 0
        self.fachada_id_counter = 0

        # ====== VARIÁVEIS GERAIS ======
        self.cidade = tk.StringVar(value="Goiânia")
        self.tempo_retorno = tk.DoubleVar(value=25.0)
        self.tempo_chuva = tk.DoubleVar(value=5.0)

        # Intensidade manual
        self.usar_i_manual = tk.BooleanVar(value=False)
        self.i_manual = tk.DoubleVar(value=0.0)

        # EQUAÇÃO (Goiânia ou genérica)
        # Goiânia: i = (903.0 * T^0.1970) / ((t + 13.8)^0.7682)
        self.a, self.b, self.c, self.d = (tk.DoubleVar(value=v) for v in [1500.0, 0.2, 20.0, 0.8])
        self.equacao_goiania = "i = (903.0 * T^0.1970) / ((t + 13.8)^0.7682)"

        # MATERIAIS E N
        self.material_tubulacao = tk.StringVar(value="PVC Rígido")
        self.material_calha = tk.StringVar(value="PVC")
        self.manning_n = {"PVC": 0.011, "Alumínio": 0.012, "Concreto": 0.015, "PVC Rígido": 0.011}

        # CALHA (retangular cheia)
        self.declividade_calha = tk.DoubleVar(value=0.5)       # %
        self.profundidade_calha_cm = tk.DoubleVar(value=8.0)   # cm

        # ÂNGULOS DE CHUVA – TRÊS CASOS
        self.angulo1 = tk.DoubleVar(value=0.0)
        self.angulo2 = tk.DoubleVar(value=63.4)   # arctg(2) ≈ 63,4°
        self.angulo3 = tk.DoubleVar(value=-63.4)  # sentido oposto

        # Quais ângulos usar
        self.usar_angulo1 = tk.BooleanVar(value=True)
        self.usar_angulo2 = tk.BooleanVar(value=True)
        self.usar_angulo3 = tk.BooleanVar(value=True)

        # Considerar vento (fator geométrico)
        self.considerar_vento = tk.BooleanVar(value=True)

        # COEFICIENTES / DIÂMETROS / TABELAS (valores padrão)
        self.coeficientes = {
            "cerâmica": 0.85,
            "metálica": 0.90,
            "fibrocimento": 0.80,
            "concreto": 0.90,
            "outro": 0.80
        }
        self.coef_fachada = {
            "reboco": 0.80,
            "cerâmica": 0.90,
            "vidro": 0.90,
            "concreto": 0.90,
            "outro": 0.80
        }

        self.diametros_comerciais = [50, 75, 100, 125, 150, 200, 250, 300]
        # CORRIGIDO: a tabela de capacidades que estava aqui não existe na NBR 10844.
        # A norma não tabela condutores verticais: o item 5.6.4 remete aos ábacos da
        # Figura 3, lidos a partir de Q, da altura da lâmina na calha (H) e do
        # comprimento do condutor (L). Para as vazões correntes em residências
        # unifamiliares a vertical de Q não intercepta as curvas de H e L, e prevalece
        # o diâmetro interno mínimo do item 5.6.3.
        self.dn_min_condutor_vertical_mm = 70.0   # NBR 10844 item 5.6.3
        self.q_limite_abaco_Lmin = 1000.0         # acima disso, consultar a Figura 3

        # ====== UI ======
        self.criar_widgets()
        self.on_config_change()

    # -------------------------------------------------------------------------
    # UI
    # -------------------------------------------------------------------------
    def criar_widgets(self):
        main = ttk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(main, bg='#f0f0f0', highlightthickness=0)
        vsb = ttk.Scrollbar(main, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.scroll = ttk.Frame(canvas, padding=15)
        canvas.create_window((0, 0), window=self.scroll, anchor='nw')
        self.scroll.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        self.root.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        ttk.Label(
            self.scroll,
            text="SISTEMA DE DIMENSIONAMENTO PLUVIAL – 3 CASOS DE CHUVA + FACHADAS",
            style='Title.TLabel'
        ).pack(pady=(0, 8))

        self.criar_frame_configuracoes()

        # Observações
        obs = ttk.LabelFrame(self.scroll, text="📝 OBSERVAÇÕES E PARÂMETROS ATUAIS", padding=10)
        obs.pack(fill=tk.X, pady=5)
        self.obs_label = ttk.Label(obs, text="", style='Obs.TLabel', wraplength=1200)
        self.obs_label.pack(fill=tk.X)

        # Ações gerais
        action = ttk.Frame(self.scroll)
        action.pack(fill=tk.X, pady=10)
        ttk.Button(action, text="🧮 CALCULAR TUDO", command=self.calcular_tudo).pack(side=tk.LEFT, padx=5)
        ttk.Button(action, text="📊 GERAR RELATÓRIO EXCEL", command=self.gerar_relatorio_completo).pack(side=tk.LEFT, padx=5)

        # Telhados, Fachadas e Elementos
        self.criar_frame_telhados()
        self.criar_frame_fachadas()
        self.criar_frame_elementos()

        # Status
        self.status_var = tk.StringVar(value="Pronto")
        ttk.Label(self.root, textvariable=self.status_var, anchor=tk.W, relief=tk.SUNKEN).pack(side=tk.BOTTOM, fill=tk.X)

    def criar_frame_configuracoes(self):
        container = ttk.Frame(self.scroll)
        container.pack(fill=tk.X, pady=5)

        # GERAL
        geral = ttk.LabelFrame(container, text="⚙️ GERAIS", padding=10)
        geral.pack(side=tk.LEFT, padx=(0, 10), anchor='n')

        ttk.Label(geral, text="Cidade:").grid(row=0, column=0, sticky=tk.W, pady=2)
        cmb = ttk.Combobox(geral, textvariable=self.cidade, values=["Goiânia", "Outra Cidade"], state="readonly", width=18)
        cmb.grid(row=0, column=1, sticky=tk.W, pady=2)
        cmb.bind('<<ComboboxSelected>>', self.on_config_change)

        ttk.Label(geral, text="Tempo de chuva (min):").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(geral, textvariable=self.tempo_chuva, width=20).grid(row=1, column=1, sticky=tk.W, pady=2)

        ttk.Label(geral, text="Tempo de retorno (anos):").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Entry(geral, textvariable=self.tempo_retorno, width=20).grid(row=2, column=1, sticky=tk.W, pady=2)

        # Intensidade manual
        ttk.Checkbutton(
            geral,
            text="Usar intensidade manual (mm/h):",
            variable=self.usar_i_manual,
            command=self.on_config_change
        ).grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Entry(geral, textvariable=self.i_manual, width=20).grid(row=3, column=1, sticky=tk.W, pady=2)

        # CALHA/TUBO
        hid = ttk.LabelFrame(container, text="📏 CALHA E TUBULAÇÃO", padding=10)
        hid.pack(side=tk.LEFT, fill=tk.X, expand=True, anchor='n')

        ttk.Label(hid, text="Material da Calha:").grid(row=0, column=0, sticky=tk.W, padx=4, pady=2)
        ttk.Combobox(
            hid,
            textvariable=self.material_calha,
            values=list(self.manning_n.keys()),
            state="readonly",
            width=12
        ).grid(row=0, column=1, sticky=tk.W, padx=4, pady=2)

        ttk.Label(hid, text="Material Tubulação:").grid(row=0, column=2, sticky=tk.W, padx=4, pady=2)
        ttk.Combobox(
            hid,
            textvariable=self.material_tubulacao,
            values=list(self.manning_n.keys()),
            state="readonly",
            width=12
        ).grid(row=0, column=3, sticky=tk.W, padx=4, pady=2)

        ttk.Label(hid, text="Declividade Calha (%):").grid(row=1, column=0, sticky=tk.W, padx=4, pady=2)
        ttk.Entry(hid, textvariable=self.declividade_calha, width=14).grid(row=1, column=1, sticky=tk.W, padx=4, pady=2)

        ttk.Label(hid, text="Profundidade Calha (cm):").grid(row=1, column=2, sticky=tk.W, padx=4, pady=2)
        ttk.Entry(hid, textvariable=self.profundidade_calha_cm, width=14).grid(row=1, column=3, sticky=tk.W, padx=4, pady=2)

        # EQUAÇÃO GENÉRICA (outras cidades)
        self.chuva_frame = ttk.LabelFrame(container, text="🌧️ EQUAÇÃO DE CHUVA (OUTRAS CIDADES)", padding=10)
        self.chuva_frame.pack(side=tk.LEFT, fill=tk.Y, anchor='n')

        ttk.Label(
            self.chuva_frame,
            text="i = (a · T^b) / ((t + c)^d)",
            style='Header.TLabel'
        ).grid(row=0, column=0, columnspan=4, sticky=tk.W, pady=(0, 6))

        ttk.Label(self.chuva_frame, text="a:").grid(row=1, column=0, sticky=tk.W)
        ttk.Entry(self.chuva_frame, textvariable=self.a, width=8).grid(row=1, column=1)
        ttk.Label(self.chuva_frame, text="b:").grid(row=1, column=2, sticky=tk.W)
        ttk.Entry(self.chuva_frame, textvariable=self.b, width=8).grid(row=1, column=3)
        ttk.Label(self.chuva_frame, text="c:").grid(row=2, column=0, sticky=tk.W)
        ttk.Entry(self.chuva_frame, textvariable=self.c, width=8).grid(row=2, column=1)
        ttk.Label(self.chuva_frame, text="d:").grid(row=2, column=2, sticky=tk.W)
        ttk.Entry(self.chuva_frame, textvariable=self.d, width=8).grid(row=2, column=3)

        ttk.Button(self.chuva_frame, text="Restaurar Padrão", command=self.restaurar_valores_padrao)\
            .grid(row=3, column=0, columnspan=4, pady=6, sticky=tk.W)

        # ÂNGULOS – TRÊS CASOS
        ang = ttk.LabelFrame(self.scroll, text="🧭 CHUVA INCLINADA – 3 CASOS", padding=10)
        ang.pack(fill=tk.X, pady=6)

        # Linha 1: checkbox + campos
        chk1 = ttk.Checkbutton(ang, text="Ângulo 1 (°):", variable=self.usar_angulo1)
        chk1.grid(row=0, column=0, sticky=tk.W, padx=4, pady=2)
        ttk.Entry(ang, textvariable=self.angulo1, width=10)\
            .grid(row=0, column=1, sticky=tk.W, padx=4, pady=2)

        chk2 = ttk.Checkbutton(ang, text="Ângulo 2 (°):", variable=self.usar_angulo2)
        chk2.grid(row=0, column=2, sticky=tk.W, padx=4, pady=2)
        ttk.Entry(ang, textvariable=self.angulo2, width=10)\
            .grid(row=0, column=3, sticky=tk.W, padx=4, pady=2)

        chk3 = ttk.Checkbutton(ang, text="Ângulo 3 (°):", variable=self.usar_angulo3)
        chk3.grid(row=0, column=4, sticky=tk.W, padx=4, pady=2)
        ttk.Entry(ang, textvariable=self.angulo3, width=10)\
            .grid(row=0, column=5, sticky=tk.W, padx=4, pady=2)

        # Linha 2: botão NBR
        ttk.Button(ang, text="Usar NBR (0°, +63,4°, −63,4°)", command=self.preencher_nbr_angulos)\
            .grid(row=1, column=0, columnspan=6, sticky=tk.W, padx=4, pady=(6, 2))

        # Linha 3: vento
        ttk.Checkbutton(
            ang,
            text="Considerar ação do vento (fator geométrico)",
            variable=self.considerar_vento,
            command=self.on_config_change
        ).grid(row=2, column=0, columnspan=6, sticky=tk.W, padx=4, pady=(2, 0))

        # Variáveis que disparam atualização
        for var in [
            self.tempo_chuva, self.tempo_retorno,
            self.a, self.b, self.c, self.d,
            self.angulo1, self.angulo2, self.angulo3,
            self.i_manual, self.usar_i_manual,
            self.usar_angulo1, self.usar_angulo2, self.usar_angulo3,
            self.considerar_vento
        ]:
            var.trace_add("write", self.on_config_change)

    def preencher_nbr_angulos(self):
        self.angulo1.set(0.0)
        self.angulo2.set(63.4)
        self.angulo3.set(-63.4)
        self.usar_angulo1.set(True)
        self.usar_angulo2.set(True)
        self.usar_angulo3.set(True)
        self.on_config_change()

    # -------------------------------------------------------------------------
    # OBSERVAÇÕES E VISIBILIDADE
    # -------------------------------------------------------------------------
    def on_config_change(self, *args):
        self.atualizar_observacoes()
        self.atualizar_visibilidade_chuva()

    def atualizar_visibilidade_chuva(self):
        if self.cidade.get().lower() in ["goiânia", "goiania"]:
            self.chuva_frame.pack_forget()
        else:
            self.chuva_frame.pack(side=tk.LEFT, fill=tk.Y, anchor='n')

    def atualizar_observacoes(self):
        try:
            cidade = self.cidade.get()
            T = self.tempo_retorno.get()
            t = self.tempo_chuva.get()
            i_calc = self.calcula_intensidade_chuva(T, t, cidade)
            i_ativa = self.obter_intensidade(T, t, cidade)

            if cidade.lower() in ["goiânia", "goiania"]:
                texto = f"🔷 FÓRMULA GOIÂNIA: {self.equacao_goiania}\n"
            else:
                texto = (
                    f"🔷 FÓRMULA GENÉRICA: i = (a·T^b)/((t+c)^d) | "
                    f"a={self.a.get():.1f}, b={self.b.get():.2f}, c={self.c.get():.1f}, d={self.d.get():.2f}\n"
                )

            texto += f"🔷 PARÂMETROS: T={T} anos | t={t} min\n"

            if self.usar_i_manual.get() and i_ativa > 0:
                texto += f"   i manual (ativa) = {i_ativa:.2f} mm/h | i calculada = {i_calc:.2f} mm/h\n"
            else:
                texto += f"   i calculada = {i_ativa:.2f} mm/h\n"

            angulos_ativos = []
            if self.usar_angulo1.get():
                angulos_ativos.append(f"{self.angulo1.get():.1f}°")
            if self.usar_angulo2.get():
                angulos_ativos.append(f"{self.angulo2.get():.1f}°")
            if self.usar_angulo3.get():
                angulos_ativos.append(f"{self.angulo3.get():.1f}°")
            if not angulos_ativos:
                angulos_str = "nenhum ângulo ativo (modo simples)"
            else:
                angulos_str = ", ".join(angulos_ativos)

            texto += (
                f"🔷 Ângulos considerados: {angulos_str} | "
                f"Vento: {'Sim' if self.considerar_vento.get() else 'Não'}"
            )
            self.obs_label.config(text=texto)
        except Exception:
            self.obs_label.config(text="Aguardando valores numéricos válidos...")

    # -------------------------------------------------------------------------
    # CHUVA (INTENSIDADE) E FATORES
    # -------------------------------------------------------------------------
    def calcula_intensidade_chuva(self, T, t, cidade):
        try:
            if cidade.lower() in ["goiânia", "goiania"]:
                # CORRIGIDO: expoentes estavam como multiplicação.
                # i = (903,0 . T^0,1970) / (t + 13,8)^0,7682
                if (t + 13.8) <= 0 or T <= 0:
                    return 0.0
                return (903.0 * (T ** 0.1970)) / ((t + 13.8) ** 0.7682)
            else:
                a = self.a.get()
                b = self.b.get()
                c = self.c.get()
                d = self.d.get()
                # CORRIGIDO: expoentes estavam como multiplicação.
                # i = (a . T^b) / (t + c)^d
                if (t + c) <= 0 or T <= 0:
                    return 0.0
                return (a * (T ** b)) / ((t + c) ** d)
        except Exception:
            return 0.0

    def obter_intensidade(self, T, t, cidade):
        try:
            if self.usar_i_manual.get():
                i = self.i_manual.get()
                if i > 0:
                    return i
            return self.calcula_intensidade_chuva(T, t, cidade)
        except Exception:
            return 0.0

    def fator_chuva_inclinada_telhado(self, alpha_graus: float, beta_graus: float, sentido: str) -> float:
        """
        Telhado (plano inclinado): fator relativo à área horizontal.
        fator = cos(|alpha ± beta|) / (cos alpha · cos beta)
        alpha: inclinação da chuva vs vertical (0° = vertical)
        beta:  inclinação do telhado vs horizontal
        sentido: 'contra' ou 'a_favor'
        """
        a = math.radians(abs(alpha_graus))
        b = math.radians(beta_graus)
        delta = abs((a - b) if sentido == 'contra' else (a + b))
        cos_a = max(math.cos(a), 1e-6)
        cos_b = max(math.cos(b), 1e-6)
        cos_d = max(math.cos(delta), 0.0)
        return cos_d / (cos_a * cos_b)

    def fator_chuva_inclinada_fachada(self, alpha_graus: float) -> float:
        """
        Fachada (plano vertical): fator relativo à área vertical.
        Uso conservador simples: f = sin(|alpha|)
        ATENÇÃO: simplificação assumida, sem respaldo normativo direto na
        NBR 10844. Deve ser declarada como hipótese no texto.
        0° (vertical) → 0; 63,4° → ~0,894; 90° (horizontal) → 1.
        """
        a = math.radians(abs(alpha_graus))
        return max(math.sin(a), 0.0)

    def _lista_angulos_ativos(self):
        angs = []
        if self.usar_angulo1.get():
            angs.append(self.angulo1.get())
        if self.usar_angulo2.get():
            angs.append(self.angulo2.get())
        if self.usar_angulo3.get():
            angs.append(self.angulo3.get())
        if not angs:
            angs = [0.0]
        return angs

    def avaliar_cenarios_telhado(self, intensidade_mm_h: float, area_h_m2: float, C: float, beta_graus: float):
        """
        Retorna (melhor, lista_todos) para o telhado.
        Se vento OFF: um único cenário, sem f (f = 1).
        Se vento ON: para cada ângulo ativo, testa contra e a favor, escolhe pior caso.
        """
        base_Lh = intensidade_mm_h * area_h_m2 * C  # L/h

        # Sem vento → cálculo simples, independente de ângulo
        if not self.considerar_vento.get():
            Q = base_Lh / 60.0
            unico = {
                "alpha": 0.0,
                "sentido": "N/A",
                "fator": 1.0,
                "area_equivalente": area_h_m2,
                "Q_Lmin": Q
            }
            return unico, [unico]

        # Com vento → vários cenários
        angs = self._lista_angulos_ativos()
        resultados = []

        def testa(alpha, sentido):
            f = self.fator_chuva_inclinada_telhado(alpha, beta_graus, sentido)
            Q = (base_Lh * f) / 60.0  # L/min
            return {
                "alpha": alpha,
                "sentido": sentido,
                "fator": f,
                "area_equivalente": area_h_m2 * f,
                "Q_Lmin": Q
            }

        for alpha in angs:
            resultados.append(testa(alpha, "contra"))
            resultados.append(testa(alpha, "a_favor"))

        melhor = max(resultados, key=lambda x: x["Q_Lmin"])
        return melhor, resultados

    def avaliar_cenarios_fachada(self, intensidade_mm_h: float, area_v_m2: float, C: float):
        """
        Retorna (melhor, lista_todos) para a fachada.
        Sem vento: f = 1; com vento: usa f = sin(|alpha|) e pior caso.
        """
        base_Lh = intensidade_mm_h * area_v_m2 * C  # L/h

        if not self.considerar_vento.get():
            Q = base_Lh / 60.0
            unico = {
                "alpha": 0.0,
                "sentido": "N/A",
                "fator": 1.0,
                "area_equivalente": area_v_m2,
                "Q_Lmin": Q
            }
            return unico, [unico]

        angs = self._lista_angulos_ativos()
        resultados = []

        def testa(alpha):
            f = self.fator_chuva_inclinada_fachada(alpha)
            Q = (base_Lh * f) / 60.0
            return {
                "alpha": alpha,
                "sentido": "N/A",
                "fator": f,
                "area_equivalente": area_v_m2 * f,
                "Q_Lmin": Q
            }

        for alpha in angs:
            resultados.append(testa(alpha))

        melhor = max(resultados, key=lambda x: x["Q_Lmin"])
        return melhor, resultados

    # -------------------------------------------------------------------------
    # CÁLCULO GERAL
    # -------------------------------------------------------------------------
    def calcular_tudo(self):
        if not self.telhados and not self.fachadas:
            messagebox.showwarning("Aviso", "Adicione pelo menos um telhado ou uma fachada para calcular.")
            return

        try:
            T = self.tempo_retorno.get()
            t = self.tempo_chuva.get()
            i = self.obter_intensidade(T, t, self.cidade.get())
            if i <= 0:
                messagebox.showerror("Erro de Cálculo", "Intensidade de chuva inválida.")
                return

            # Telhados
            for telhado in self.telhados:
                C = telhado.get("coeficiente")
                if C is None:
                    C = self.coeficientes.get(telhado["tipo_telha"].lower(), 0.8)
                A_h = telhado["area"]
                beta = telhado["inclinacao"]

                pior, todos_cenarios = self.avaliar_cenarios_telhado(i, A_h, C, beta)
                telhado.update({
                    "intensidade": i,
                    "area_projetada": pior["area_equivalente"],
                    "vazao_Lmin": pior["Q_Lmin"],
                    "chuva_alpha_graus": pior["alpha"],
                    "chuva_sentido": pior["sentido"],
                    "chuva_fator": pior["fator"],
                    "cenarios_chuva": todos_cenarios
                })

            # Fachadas
            for fachada in self.fachadas:
                C = fachada.get("coeficiente")
                if C is None:
                    C = self.coef_fachada.get(fachada["material"].lower(), 0.8)
                A_v = fachada["largura"] * fachada["altura"]
                pior, todos_cenarios = self.avaliar_cenarios_fachada(i, A_v, C)
                fachada.update({
                    "intensidade": i,
                    "area_equivalente": pior["area_equivalente"],
                    "vazao_Lmin": pior["Q_Lmin"],
                    "chuva_alpha_graus": pior["alpha"],
                    "chuva_sentido": pior["sentido"],
                    "chuva_fator": pior["fator"],
                    "cenarios_chuva": todos_cenarios
                })

            self.atualizar_treeview_telhados()
            self.atualizar_treeview_fachadas()

            self.status_var.set("Vazões calculadas. Calculando elementos...")
            self.root.update()

            # Elementos
            if self.elementos:
                self.calcular_vazoes_elementos()
                self.dimensionar_elementos()

            self.atualizar_treeview_elementos()
            self.status_var.set("Cálculos concluídos com sucesso!")
            messagebox.showinfo("Sucesso", "Todos os cálculos foram concluídos!")

        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu um erro durante os cálculos:\n{e}")
            self.status_var.set(f"Erro: {e}")

    # -------------------------------------------------------------------------
    # VAZÕES EM ELEMENTOS
    # -------------------------------------------------------------------------
    def calcular_vazoes_elementos(self):
        vazoes = {t['id']: t.get('vazao_Lmin', 0.0) for t in self.telhados}
        vazoes.update({f['id']: f.get('vazao_Lmin', 0.0) for f in self.fachadas})

        pendentes = self.elementos[:]
        for _ in range(len(pendentes) + 1):
            resto = []
            for elem in pendentes:
                total = 0.0
                ok = True
                for f in elem['fontes']:
                    src = f['id_fonte']
                    if src in vazoes:
                        total += vazoes[src] * (f.get('contribuicao', 100.0) / 100.0)
                    else:
                        ok = False
                        break
                if ok:
                    elem['vazao_Lmin'] = total
                else:
                    resto.append(elem)
            if not resto or len(resto) == len(pendentes):
                break
            pendentes = resto

    # -------------------------------------------------------------------------
    # DIMENSIONAMENTO: CALHA (retangular), VERT/HORIZ
    # -------------------------------------------------------------------------
    def dimensionar_elementos(self):
        n_calha = self.manning_n.get(self.material_calha.get(), 0.011)
        n_tubo = self.manning_n.get(self.material_tubulacao.get(), 0.011)
        S_calha = self.declividade_calha.get() / 100.0
        h_m = self.profundidade_calha_cm.get() / 100.0

        for elem in self.elementos:
            Q_Lmin = elem.get('vazao_Lmin', 0.0)
            Q_m3s = Q_Lmin / 60000.0

            if elem['tipo'] == 'Calha':
                largura_cm = self.largura_calha_minima_cm(Q_m3s, h_m, S_calha, n_calha)
                elem['dimensao'] = f"{largura_cm:.1f}x{h_m * 100:.1f} cm (LxH)"
                elem['param_str'] = f"S={self.declividade_calha.get()}%"

            elif elem['tipo'] == 'Condutor Vertical':
                # CORRIGIDO: critério conforme NBR 10844 itens 5.6.3 e 5.6.4.
                diam = self.arredondar_diametro_comercial(self.dn_min_condutor_vertical_mm)
                if Q_Lmin > self.q_limite_abaco_Lmin:
                    obs = "VERIFICAR ábaco Fig. 3"
                else:
                    obs = "mínimo normativo (5.6.3)"
                elem['dimensao'] = f"Ø {diam} mm"
                elem['param_str'] = f"h={elem.get('altura', 0.0):.2f}m | {obs}"

            elif elem['tipo'] == 'Condutor Horizontal':
                S = elem.get('declividade', 0.5) / 100.0
                if S > 0 and Q_m3s > 0:
                    # CORRIGIDO: NBR 10844 item 5.4 limita a lâmina a 2/3 do diâmetro.
                    # K = 0,3117 corresponde à seção plena; K = 0,2443 à seção a 2/3.
                    D_m = ((Q_m3s * n_tubo) / (K_SECAO_2_3 * math.sqrt(S))) ** (3 / 8)
                    D_mm = D_m * 1000.0
                    elem['dimensao'] = f"Ø {self.arredondar_diametro_comercial(D_mm)} mm"
                    elem['param_str'] = f"S={elem.get('declividade', 0.0)}%"
                else:
                    elem['dimensao'] = "Inválido (S=0 ou Q=0)"
                    elem['param_str'] = f"S={elem.get('declividade', 0.0)}%"

    def largura_calha_minima_cm(self, Q, h, S, n):
        """Busca largura mínima (método simples) para calha retangular cheia (b x h).
        ATENÇÃO: dimensionamento por Manning com seção plena, sem borda livre e sem
        redução de capacidade para calhas com curvas ou mudanças de direção.
        Deve ser declarado como hipótese no texto.
        """
        if not all(x > 0 for x in [Q, h, S, n]):
            return 0.0
        b = 0.01  # 1 cm
        while b <= 2.0:  # até 2 m de largura
            A = b * h
            P = b + 2 * h
            R = A / P
            Q_calc = (1.0 / n) * A * (R ** (2.0 / 3.0)) * math.sqrt(S)
            if Q_calc >= Q:
                return b * 100.0  # cm
            b += 0.001  # 1 mm
        return 200.0

    def arredondar_diametro_comercial(self, d_mm):
        for D in self.diametros_comerciais:
            if d_mm <= D:
                return D
        return self.diametros_comerciais[-1]

    # -------------------------------------------------------------------------
    # TELHADOS UI
    # -------------------------------------------------------------------------
    def criar_frame_telhados(self):
        frame = ttk.LabelFrame(self.scroll, text="🏠 TELHADOS", padding=15)
        frame.pack(fill=tk.X, pady=5, expand=True)

        b = ttk.Frame(frame)
        b.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(b, text="➕ Adicionar Telhado", command=self.adicionar_telhado).pack(side=tk.LEFT, padx=5)
        ttk.Button(b, text="📤 Importar CSV/Excel", command=self.importar_csv).pack(side=tk.LEFT, padx=5)
        ttk.Button(b, text="🗑️ Remover Selecionado", command=self.remover_telhado).pack(side=tk.LEFT, padx=5)

        cols = [("ID", 60), ("Area", 100), ("Inclinacao", 100), ("Tipo", 140), ("Vazao", 130)]
        heads = ["ID", "Área (m²)", "Incl. (°)", "Tipo Telha", "Vazão (L/min)"]
        self.tree_telhados = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", height=6)
        for (cid, w), h in zip(cols, heads):
            self.tree_telhados.heading(cid, text=h)
            self.tree_telhados.column(cid, width=w, anchor=tk.CENTER)
        self.tree_telhados.pack(fill=tk.X, expand=True)

    def atualizar_treeview_telhados(self):
        self.tree_telhados.delete(*self.tree_telhados.get_children())
        for t in self.telhados:
            self.tree_telhados.insert(
                "",
                tk.END,
                values=(
                    t['id'],
                    f"{t['area']:.2f}",
                    f"{t['inclinacao']:.1f}",
                    t["tipo_telha"],
                    f"{t.get('vazao_Lmin', 0.0):.2f}"
                )
            )

    def novo_id_telhado(self):
        self.telhado_id_counter += 1
        return f"T{self.telhado_id_counter:02d}"

    def adicionar_telhado(self):
        d = tk.Toplevel(self.root)
        d.title("Adicionar Telhado")
        d.transient(self.root)
        d.grab_set()
        f = ttk.Frame(d, padding=20)
        f.pack(fill=tk.BOTH, expand=True)

        area = tk.DoubleVar()
        beta = tk.DoubleVar()
        tipo = tk.StringVar(value="cerâmica")
        coefC = tk.DoubleVar(value=self.coeficientes["cerâmica"])

        ttk.Label(f, text="Área (m²):").pack(anchor=tk.W)
        ttk.Entry(f, textvariable=area).pack(fill=tk.X, pady=5)

        ttk.Label(f, text="Inclinação (°):").pack(anchor=tk.W)
        ttk.Entry(f, textvariable=beta).pack(fill=tk.X, pady=5)

        ttk.Label(f, text="Tipo de Telha:").pack(anchor=tk.W)
        cmb_tipo = ttk.Combobox(f, textvariable=tipo, values=list(self.coeficientes.keys()), state="readonly")
        cmb_tipo.pack(fill=tk.X)

        ttk.Label(f, text="Coeficiente C (0–1):").pack(anchor=tk.W, pady=(8, 0))
        ttk.Entry(f, textvariable=coefC).pack(fill=tk.X, pady=5)

        def on_tipo_change(*args):
            t = tipo.get().lower()
            if t in self.coeficientes:
                coefC.set(self.coeficientes[t])

        tipo.trace_add("write", on_tipo_change)

        b = ttk.Frame(f)
        b.pack(fill=tk.X, pady=(20, 0))
        ttk.Button(
            b,
            text="Adicionar",
            command=lambda: self.confirmar_adicionar_telhado(d, area.get(), beta.get(), tipo.get(), coefC.get())
        ).pack(side=tk.RIGHT)
        ttk.Button(b, text="Cancelar", command=d.destroy).pack(side=tk.RIGHT, padx=5)

    def confirmar_adicionar_telhado(self, dlg, area, beta, tipo, C):
        if not (area > 0 and beta >= 0 and tipo):
            messagebox.showerror("Erro", "Preencha todos os campos com valores válidos.", parent=dlg)
            return
        if not (0 < C <= 1):
            messagebox.showerror("Erro", "Coeficiente C deve estar entre 0 e 1.", parent=dlg)
            return

        self.telhados.append({
            "id": self.novo_id_telhado(),
            "area": area,
            "inclinacao": beta,
            "tipo_telha": tipo,
            "coeficiente": C
        })
        self.atualizar_treeview_telhados()
        self.status_var.set(f"Telhado {self.telhados[-1]['id']} adicionado.")
        dlg.destroy()

    def remover_telhado(self):
        sel = self.tree_telhados.selection()
        if not sel:
            return
        tid = self.tree_telhados.item(sel[0])['values'][0]
        if any(f['id_fonte'] == tid for e in self.elementos for f in e['fontes']):
            messagebox.showerror("Erro", f"Não é possível remover o telhado {tid}, pois ele alimenta um elemento.")
            return
        self.telhados = [t for t in self.telhados if t['id'] != tid]
        self.atualizar_treeview_telhados()
        self.status_var.set(f"Telhado {tid} removido.")

    # -------------------------------------------------------------------------
    # FACHADAS UI
    # -------------------------------------------------------------------------
    def criar_frame_fachadas(self):
        frame = ttk.LabelFrame(self.scroll, text="🏢 FACHADAS (PAREDES VERTICAIS)", padding=15)
        frame.pack(fill=tk.X, pady=5, expand=True)

        b = ttk.Frame(frame)
        b.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(b, text="➕ Adicionar Fachada", command=self.adicionar_fachada).pack(side=tk.LEFT, padx=5)
        ttk.Button(b, text="🗑️ Remover Selecionada", command=self.remover_fachada).pack(side=tk.LEFT, padx=5)

        cols = [("ID", 60), ("Largura", 100), ("Altura", 100), ("Material", 140), ("Vazao", 130)]
        heads = ["ID", "Largura (m)", "Altura (m)", "Material", "Vazão (L/min)"]
        self.tree_fachadas = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", height=5)
        for (cid, w), h in zip(cols, heads):
            self.tree_fachadas.heading(cid, text=h)
            self.tree_fachadas.column(cid, width=w, anchor=tk.CENTER)
        self.tree_fachadas.pack(fill=tk.X, expand=True)

    def atualizar_treeview_fachadas(self):
        self.tree_fachadas.delete(*self.tree_fachadas.get_children())
        for f in self.fachadas:
            self.tree_fachadas.insert(
                "",
                tk.END,
                values=(
                    f['id'],
                    f"{f['largura']:.2f}",
                    f"{f['altura']:.2f}",
                    f["material"],
                    f"{f.get('vazao_Lmin', 0.0):.2f}"
                )
            )

    def novo_id_fachada(self):
        self.fachada_id_counter += 1
        return f"F{self.fachada_id_counter:02d}"

    def adicionar_fachada(self):
        d = tk.Toplevel(self.root)
        d.title("Adicionar Fachada")
        d.transient(self.root)
        d.grab_set()
        f = ttk.Frame(d, padding=20)
        f.pack(fill=tk.BOTH, expand=True)

        largura = tk.DoubleVar()
        altura = tk.DoubleVar()
        material = tk.StringVar(value="reboco")
        coefC = tk.DoubleVar(value=self.coef_fachada["reboco"])

        ttk.Label(f, text="Largura (m):").pack(anchor=tk.W)
        ttk.Entry(f, textvariable=largura).pack(fill=tk.X, pady=5)

        ttk.Label(f, text="Altura (m):").pack(anchor=tk.W)
        ttk.Entry(f, textvariable=altura).pack(fill=tk.X, pady=5)

        ttk.Label(f, text="Material:").pack(anchor=tk.W)
        cmb_mat = ttk.Combobox(f, textvariable=material, values=list(self.coef_fachada.keys()), state="readonly")
        cmb_mat.pack(fill=tk.X)

        ttk.Label(f, text="Coeficiente C (0–1):").pack(anchor=tk.W, pady=(8, 0))
        ttk.Entry(f, textvariable=coefC).pack(fill=tk.X, pady=5)

        def on_mat_change(*args):
            m = material.get().lower()
            if m in self.coef_fachada:
                coefC.set(self.coef_fachada[m])

        material.trace_add("write", on_mat_change)

        b = ttk.Frame(f)
        b.pack(fill=tk.X, pady=(20, 0))
        ttk.Button(
            b,
            text="Adicionar",
            command=lambda: self.confirmar_adicionar_fachada(d, largura.get(), altura.get(), material.get(), coefC.get())
        ).pack(side=tk.RIGHT)
        ttk.Button(b, text="Cancelar", command=d.destroy).pack(side=tk.RIGHT, padx=5)

    def confirmar_adicionar_fachada(self, dlg, largura, altura, material, C):
        if not (largura > 0 and altura > 0 and material):
            messagebox.showerror("Erro", "Preencha todos os campos com valores válidos.", parent=dlg)
            return
        if not (0 < C <= 1):
            messagebox.showerror("Erro", "Coeficiente C deve estar entre 0 e 1.", parent=dlg)
            return

        self.fachadas.append({
            "id": self.novo_id_fachada(),
            "largura": largura,
            "altura": altura,
            "material": material,
            "coeficiente": C
        })
        self.atualizar_treeview_fachadas()
        self.status_var.set(f"Fachada {self.fachadas[-1]['id']} adicionada.")
        dlg.destroy()

    def remover_fachada(self):
        sel = self.tree_fachadas.selection()
        if not sel:
            return
        fid = self.tree_fachadas.item(sel[0])['values'][0]
        if any(f['id_fonte'] == fid for e in self.elementos for f in e['fontes']):
            messagebox.showerror("Erro", f"Não é possível remover a fachada {fid}, pois ela alimenta um elemento.")
            return
        self.fachadas = [f for f in self.fachadas if f['id'] != fid]
        self.atualizar_treeview_fachadas()
        self.status_var.set(f"Fachada {fid} removida.")

    # -------------------------------------------------------------------------
    # ELEMENTOS UI
    # -------------------------------------------------------------------------
    def criar_frame_elementos(self):
        fr = ttk.LabelFrame(self.scroll, text="🔗 ELEMENTOS DE DRENAGEM (Calhas e Condutores)", padding=15)
        fr.pack(fill=tk.BOTH, pady=5, expand=True)

        b = ttk.Frame(fr)
        b.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(b, text="➕ Adicionar Elemento", command=self.abrir_dialogo_adicionar_elemento).pack(side=tk.LEFT, padx=5)
        ttk.Button(b, text="🗑️ Remover Selecionado", command=self.remover_elemento).pack(side=tk.LEFT, padx=5)

        cols = [("ID", 100), ("Tipo", 150), ("Fontes", 300), ("Param", 140), ("Vazao", 130), ("Dim", 160)]
        heads = ["ID", "Tipo", "Fontes", "Parâmetro", "Vazão (L/min)", "Dimensão Final"]

        self.tree_elementos = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", height=7)
        for (cid, w), h in zip(cols, heads):
            self.tree_elementos.heading(cid, text=h)
            self.tree_elementos.column(cid, width=w, anchor=tk.W)
        self.tree_elementos.pack(fill=tk.BOTH, expand=True)

    def abrir_dialogo_adicionar_elemento(self):
        if not self.telhados and not self.fachadas and not self.elementos:
            messagebox.showerror("Aviso", "Cadastre telhado/fachada antes de adicionar elementos.")
            return

        d = tk.Toplevel(self.root)
        d.title("Adicionar Elemento")
        d.transient(self.root)
        d.grab_set()
        f = ttk.Frame(d, padding=15)
        f.pack(fill=tk.BOTH, expand=True)

        elem_id = tk.StringVar()
        elem_tipo = tk.StringVar()
        fontes_sel = []

        param_altura = tk.DoubleVar(value=3.0)   # vertical
        param_decliv = tk.DoubleVar(value=2.0)   # horizontal

        ttk.Label(f, text="ID do Elemento (Ex: C-01, CV-01):").pack(anchor=tk.W)
        ttk.Entry(f, textvariable=elem_id).pack(fill=tk.X, pady=(0, 8))

        ttk.Label(f, text="Tipo de Elemento:").pack(anchor=tk.W)
        cmb = ttk.Combobox(f, textvariable=elem_tipo, values=["Calha", "Condutor Vertical", "Condutor Horizontal"], state="readonly")
        cmb.pack(fill=tk.X, pady=(0, 8))

        param_frame = ttk.Frame(f)
        param_frame.pack(fill=tk.X, pady=(0, 8))
        lbl_param = ttk.Label(param_frame, text="Parâmetro:")
        ent_param = ttk.Entry(param_frame)

        fontes_frame = ttk.LabelFrame(f, text="Fontes de Contribuição", padding=10)
        fontes_frame.pack(fill=tk.BOTH, expand=True)
        add = ttk.Frame(fontes_frame)
        add.pack(fill=tk.X, pady=5)
        ttk.Label(add, text="Fonte:").pack(side=tk.LEFT, padx=(0, 5))
        cmb_fontes = ttk.Combobox(add, state="readonly", width=22)
        cmb_fontes.pack(side=tk.LEFT, padx=5)
        lbl_contrib = ttk.Label(add, text="Contribuição (%):")
        ent_contrib = ttk.Entry(add, width=8)
        btn_add = ttk.Button(add, text="Adicionar Fonte")
        btn_add.pack(side=tk.RIGHT)

        tree = ttk.Treeview(fontes_frame, columns=("ID", "Tipo", "Contrib"), show="headings", height=6)
        tree.heading("ID", text="ID da Fonte")
        tree.column("ID", width=160)
        tree.heading("Tipo", text="Tipo")
        tree.column("Tipo", width=160)
        tree.heading("Contrib", text="Contrib. (%)")
        tree.column("Contrib", width=110, anchor=tk.CENTER)
        tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        def on_tipo():
            tipo = elem_tipo.get()
            fontes = []
            lbl_param.pack_forget()
            ent_param.pack_forget()

            if tipo == "Calha":
                fontes = [t['id'] for t in self.telhados] + [f['id'] for f in self.fachadas]
                lbl_contrib.pack(side=tk.LEFT, padx=(10, 5))
                ent_contrib.pack(side=tk.LEFT)
                ent_contrib.delete(0, tk.END)
                ent_contrib.insert(0, "100")
            else:
                lbl_contrib.pack_forget()
                ent_contrib.pack_forget()
                if tipo == "Condutor Vertical":
                    fontes = [e['id'] for e in self.elementos if e['tipo'] == 'Calha']
                    lbl_param.config(text="Altura (m):")
                    ent_param.config(textvariable=param_altura)
                    lbl_param.pack(side=tk.LEFT)
                    ent_param.pack(side=tk.LEFT)
                elif tipo == "Condutor Horizontal":
                    fontes = [e['id'] for e in self.elementos if e['tipo'] in ['Condutor Vertical', 'Condutor Horizontal']]
                    lbl_param.config(text="Declividade (%):")
                    ent_param.config(textvariable=param_decliv)
                    lbl_param.pack(side=tk.LEFT)
                    ent_param.pack(side=tk.LEFT)

            cmb_fontes['values'] = fontes
            if fontes:
                cmb_fontes.current(0)

        elem_tipo.trace_add("write", lambda *a: on_tipo())

        def add_fonte():
            idf = cmb_fontes.get()
            tipo = elem_tipo.get()
            if not idf or any(f['id_fonte'] == idf for f in fontes_sel):
                return

            if idf.startswith("T"):
                tipo_fonte = "Telhado"
            elif idf.startswith("F"):
                tipo_fonte = "Fachada"
            else:
                tipo_fonte = next((e['tipo'] for e in self.elementos if e['id'] == idf), "Elemento")

            nf = {'id_fonte': idf, 'tipo_fonte': tipo_fonte}
            if tipo == "Calha":
                try:
                    c = float(ent_contrib.get())
                    assert 0 < c <= 100
                    nf['contribuicao'] = c
                except Exception:
                    messagebox.showerror("Erro", "Contribuição deve estar entre 1 e 100.")
                    return
                tree.insert("", "end", values=(idf, tipo_fonte, f"{c:.1f}"))
            else:
                tree.insert("", "end", values=(idf, tipo_fonte, "100.0"))
            fontes_sel.append(nf)

        btn_add.config(command=add_fonte)

        def salvar():
            idv = elem_id.get().strip()
            tip = elem_tipo.get()
            if not idv or not tip or not fontes_sel:
                messagebox.showerror("Erro", "Preencha todos os campos e adicione ao menos uma fonte.", parent=d)
                return
            if any(e['id'] == idv for e in self.elementos) or \
               any(t['id'] == idv for t in self.telhados) or \
               any(fa['id'] == idv for fa in self.fachadas):
                messagebox.showerror("Erro", "Este ID já está em uso.", parent=d)
                return

            novo = {"id": idv, "tipo": tip, "fontes": fontes_sel}
            if tip == "Condutor Vertical":
                novo['altura'] = param_altura.get()
            elif tip == "Condutor Horizontal":
                novo['declividade'] = param_decliv.get()
            self.elementos.append(novo)
            self.atualizar_treeview_elementos()
            self.status_var.set(f"Elemento {idv} adicionado.")
            d.destroy()

        bf = ttk.Frame(f)
        bf.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(bf, text="Salvar Elemento", command=salvar).pack(side=tk.RIGHT)
        ttk.Button(bf, text="Cancelar", command=d.destroy).pack(side=tk.RIGHT, padx=5)

    def remover_elemento(self):
        sel = self.tree_elementos.selection()
        if not sel:
            return
        eid = self.tree_elementos.item(sel[0])['values'][0]
        if any(f['id_fonte'] == eid for e in self.elementos for f in e['fontes']):
            messagebox.showerror("Erro", f"Não é possível remover o elemento {eid}, pois ele alimenta outro.")
            return
        self.elementos = [e for e in self.elementos if e['id'] != eid]
        self.atualizar_treeview_elementos()
        self.status_var.set(f"Elemento {eid} removido.")

    def atualizar_treeview_elementos(self):
        self.tree_elementos.delete(*self.tree_elementos.get_children())
        for e in self.elementos:
            fontes_str = ", ".join(
                f"{f['id_fonte']} ({f.get('contribuicao', 100)}%)" if f.get('contribuicao') != 100 else f['id_fonte']
                for f in e['fontes']
            )
            self.tree_elementos.insert(
                "",
                tk.END,
                values=(
                    e['id'],
                    e['tipo'],
                    fontes_str,
                    e.get('param_str', 'N/A'),
                    f"{e.get('vazao_Lmin', 0.0):.2f}",
                    e.get('dimensao', 'N/A')
                )
            )

    # -------------------------------------------------------------------------
    # IMPORT / EXPORT
    # -------------------------------------------------------------------------
    def importar_csv(self):
        fp = filedialog.askopenfilename(
            title="Selecionar arquivo CSV/Excel",
            filetypes=[("Planilhas", ".csv *.xlsx"), ("Todos", ".*")]
        )
        if not fp:
            return
        try:
            dados = pd.read_csv(fp) if fp.lower().endswith('.csv') else pd.read_excel(fp)
            for _, row in dados.iterrows():
                tipo = str(row['Tipo de Telha'])
                self.telhados.append({
                    "id": self.novo_id_telhado(),
                    "area": float(row['Área (m²)']),
                    "inclinacao": float(row['Inclinação (°)']),
                    "tipo_telha": tipo,
                    "coeficiente": self.coeficientes.get(tipo.lower(), 0.8)
                })
            self.atualizar_treeview_telhados()
            self.status_var.set(f"Importados {len(dados)} telhados de {os.path.basename(fp)}")
        except Exception as e:
            messagebox.showerror(
                "Erro de Importação",
                "Falha ao ler o arquivo.\nExija colunas: 'Área (m²)', 'Inclinação (°)', 'Tipo de Telha'.\n\nErro: {}".format(e)
            )

    def gerar_relatorio_completo(self):
        if not self.telhados and not self.fachadas and not self.elementos:
            messagebox.showwarning("Aviso", "Nenhum dado para gerar relatório.")
            return
        fp = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
            title="Salvar Relatório Excel"
        )
        if not fp:
            return

        try:
            with pd.ExcelWriter(fp, engine='openpyxl') as w:
                # Info Projeto
                i_show = None
                if self.telhados and 'intensidade' in self.telhados[0]:
                    i_show = f"{self.telhados[0]['intensidade']:.2f}"
                elif self.fachadas and 'intensidade' in self.fachadas[0]:
                    i_show = f"{self.fachadas[0]['intensidade']:.2f}"
                else:
                    i_show = "N/A"

                info = {
                    "Parâmetro": [
                        "Data", "Cidade", "T (anos)", "t (min)", "i (mm/h)",
                        "Ângulo 1 (°)", "Ângulo 2 (°)", "Ângulo 3 (°)",
                        "Ângulo 1 ativo", "Ângulo 2 ativo", "Ângulo 3 ativo",
                        "Vento"
                    ],
                    "Valor": [
                        datetime.now().strftime("%d/%m/%Y %H:%M"),
                        self.cidade.get(),
                        self.tempo_retorno.get(),
                        self.tempo_chuva.get(),
                        i_show,
                        self.angulo1.get(),
                        self.angulo2.get(),
                        self.angulo3.get(),
                        "Sim" if self.usar_angulo1.get() else "Não",
                        "Sim" if self.usar_angulo2.get() else "Não",
                        "Sim" if self.usar_angulo3.get() else "Não",
                        "Sim" if self.considerar_vento.get() else "Não"
                    ]
                }
                pd.DataFrame(info).to_excel(w, sheet_name='Info Projeto', index=False)

                # Telhados
                if self.telhados:
                    df_t = pd.DataFrame(self.telhados)
                    if 'cenarios_chuva' in df_t.columns:
                        df_t = df_t.drop(columns=['cenarios_chuva'])
                    cols_first = [
                        "id", "area", "inclinacao", "tipo_telha",
                        "coeficiente", "intensidade", "vazao_Lmin", "area_projetada",
                        "chuva_alpha_graus", "chuva_sentido", "chuva_fator"
                    ]
                    cols = [c for c in cols_first if c in df_t.columns] + \
                           [c for c in df_t.columns if c not in cols_first]
                    df_t = df_t[cols]
                    df_t.to_excel(w, sheet_name='Resultados Telhados', index=False)

                # Fachadas
                if self.fachadas:
                    df_f = pd.DataFrame(self.fachadas)
                    if 'cenarios_chuva' in df_f.columns:
                        df_f = df_f.drop(columns=['cenarios_chuva'])
                    cols_first_f = [
                        "id", "largura", "altura", "material",
                        "coeficiente", "intensidade", "vazao_Lmin", "area_equivalente",
                        "chuva_alpha_graus", "chuva_sentido", "chuva_fator"
                    ]
                    cols_f = [c for c in cols_first_f if c in df_f.columns] + \
                             [c for c in df_f.columns if c not in cols_first_f]
                    df_f = df_f[cols_f]
                    df_f.to_excel(w, sheet_name='Resultados Fachadas', index=False)

                # Elementos
                if self.elementos:
                    df_e = pd.DataFrame(self.elementos)
                    if 'fontes' in df_e.columns:
                        df_e['fontes'] = df_e['fontes'].astype(str)
                    df_e.to_excel(w, sheet_name='Resultados Elementos', index=False)

                # Cenários de Chuva (detalhado)
                linhas = []
                for t in self.telhados:
                    for cenario in t.get("cenarios_chuva", []):
                        linhas.append({
                            "Tipo": "Telhado",
                            "ID": t.get("id", ""),
                            "Área base (m²)": t.get("area", ""),
                            "Inclinação telhado (°)": t.get("inclinacao", ""),
                            "Revestimento/Material": t.get("tipo_telha", ""),
                            "Coeficiente C": t.get("coeficiente", ""),
                            "Intensidade (mm/h)": t.get("intensidade", ""),
                            "Ângulo α (°)": cenario.get("alpha", ""),
                            "Sentido": cenario.get("sentido", ""),
                            "Fator geométrico (-)": cenario.get("fator", ""),
                            "Área equivalente (m²)": cenario.get("area_equivalente", ""),
                            "Vazão (L/min)": cenario.get("Q_Lmin", "")
                        })
                for fa in self.fachadas:
                    A_v = fa.get("largura", 0) * fa.get("altura", 0)
                    for cenario in fa.get("cenarios_chuva", []):
                        linhas.append({
                            "Tipo": "Fachada",
                            "ID": fa.get("id", ""),
                            "Área base (m²)": A_v,
                            "Inclinação telhado (°)": "N/A",
                            "Revestimento/Material": fa.get("material", ""),
                            "Coeficiente C": fa.get("coeficiente", ""),
                            "Intensidade (mm/h)": fa.get("intensidade", ""),
                            "Ângulo α (°)": cenario.get("alpha", ""),
                            "Sentido": cenario.get("sentido", ""),
                            "Fator geométrico (-)": cenario.get("fator", ""),
                            "Área equivalente (m²)": cenario.get("area_equivalente", ""),
                            "Vazão (L/min)": cenario.get("Q_Lmin", "")
                        })
                if linhas:
                    pd.DataFrame(linhas).to_excel(w, sheet_name='Cenários de Chuva', index=False)

            self.status_var.set(f"Relatório salvo em: {os.path.basename(fp)}")
            messagebox.showinfo("Sucesso", "Relatório Excel gerado com sucesso!")

        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível salvar o relatório:\n{e}")

    # -------------------------------------------------------------------------
    # UTIL
    # -------------------------------------------------------------------------
    def restaurar_valores_padrao(self):
        self.a.set(1500.0)
        self.b.set(0.2)
        self.c.set(20.0)
        self.d.set(0.8)


if __name__ == "__main__":
    root = tk.Tk()
    app = VazaoTelhadoApp(root)
    root.mainloop()