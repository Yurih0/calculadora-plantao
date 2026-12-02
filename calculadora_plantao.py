from dataclasses import asdict, dataclass, field

MINIMO_PADRAO = 15

CREDITOS = [("cedo_entrada", "entrada antecipada"), ("extra_saida", "saída tardia")]
DEBITOS = [("atraso_entrada", "atraso"), ("cedo_saida", "saída antecipada")]


def para_minutos(hhmm: str) -> int:
    """Converte horário HH:MM em minutos desde 00:00."""
    try:
        h, m = hhmm.strip().split(":")
        h, m = int(h), int(m)
    except ValueError:
        raise ValueError(f"Horário inválido: '{hhmm}'. Use o formato HH:MM.")
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"Horário fora do intervalo: '{hhmm}'.")
    return h * 60 + m


def brl(valor: float) -> str:
    """Formata um valor numérico em Real brasileiro (BRL)."""
    texto = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {texto}" if valor < 0 else f"R$ {texto}"


def _diferenca(real: int, escalado: int) -> int:
    d = (real - escalado) % 1440
    return d - 1440 if d > 720 else d


@dataclass
class Eventos:
    duracao: int
    atraso_entrada: int = 0
    cedo_entrada: int = 0
    extra_saida: int = 0
    cedo_saida: int = 0


def calcular_eventos(esc_ent: str, esc_sai: str, real_ent: str, real_sai: str) -> Eventos:
    """Calcula duração do plantão e desvios de entrada e saída em minutos."""
    s, e = para_minutos(esc_ent), para_minutos(esc_sai)
    i, o = para_minutos(real_ent), para_minutos(real_sai)
    d_ent, d_sai = _diferenca(i, s), _diferenca(o, e)
    return Eventos(
        duracao=(e - s) % 1440 or 1440,
        atraso_entrada=max(d_ent, 0),
        cedo_entrada=max(-d_ent, 0),
        extra_saida=max(d_sai, 0),
        cedo_saida=max(-d_sai, 0),
    )


@dataclass
class Saldo:
    minutos: int
    formula: str = ""
    notas: list = field(default_factory=list)
    saldo_bruto: int = 0
    usados: set = field(default_factory=set)


def _soma(itens) -> str:
    return " + ".join(f"{m} min de {nome}" for m, nome in itens)


def calcular_saldo(ev: Eventos, modo: str = "completo", minimo: int = MINIMO_PADRAO,
                   minimo_no_saldo: bool = True) -> Saldo:
    """Saldo em minutos: positivo = hora extra, negativo = desconto.

    Cada evento só vale sozinho a partir do mínimo (15 min inclusive conta).
    modo "completo": hora extra e desconto; minutos menores do lado oposto abatem o saldo.
    modo "desconto": só desconta, sem hora extra.
    """
    if modo not in ("completo", "desconto"):
        raise ValueError(f"Modo inválido: '{modo}'. Use 'completo' ou 'desconto'.")
    if minimo < 0:
        raise ValueError("O mínimo de minutos não pode ser negativo.")

    def vale(m: int) -> bool:
        return m > 0 and m >= minimo

    cred = [(getattr(ev, c), n, c) for c, n in CREDITOS]
    deb = [(getattr(ev, c), n, c) for c, n in DEBITOS]
    cred_v = [(m, n) for m, n, _ in cred if vale(m)]
    deb_v = [(m, n) for m, n, _ in deb if vale(m)]
    cred_t = [(m, n) for m, n, _ in cred if m > 0]
    deb_t = [(m, n) for m, n, _ in deb if m > 0]
    vc, vd = sum(m for m, _ in cred_v), sum(m for m, _ in deb_v)
    rc, rd = sum(m for m, _ in cred_t), sum(m for m, _ in deb_t)
    notas, usados, net, bruto, formula = [], set(), 0, 0, ""

    def fecha(n: int, sinal: int) -> int:
        if n <= 0 or (minimo_no_saldo and not vale(n)):
            notas.append(
                f"Saldo de {max(n, 0)} min fica abaixo de {minimo} min: nada é "
                f"{'acrescentado' if sinal > 0 else 'descontado'}."
            )
            return 0
        return sinal * n

    if modo == "desconto":
        bruto = -vd
        net, formula = -vd, _soma(deb_v)
        usados |= {c for m, _, c in deb if vale(m)}
        usados |= {c for _, _, c in cred}
        for m, _, _ in cred:
            if m > 0:
                notas.append("Hora extra e entrada antecipada não são calculadas nesta modalidade.")
                break
    elif vc and not vd:
        usados |= {c for m, _, c in cred if vale(m)} | {c for m, _, c in deb if m > 0}
        n = vc - rd
        bruto = n
        if rd:
            notas.append(f"Hora extra de {vc} min abatida em {_soma(deb_t)}: saldo de {n} min.")
        net = fecha(n, 1)
        formula = _soma(cred_v) + (f" − {_soma(deb_t)}" if rd else "")
    elif vd and not vc:
        usados |= {c for m, _, c in deb if vale(m)} | {c for m, _, c in cred if m > 0}
        n = vd - rc
        bruto = -n
        if rc:
            notas.append(f"Desconto de {vd} min reduzido em {_soma(cred_t)}: saldo de {n} min.")
        net = fecha(n, -1)
        formula = _soma(deb_v) + (f" − {_soma(cred_t)}" if rc else "")
    elif vc and vd:
        n = vc - vd
        bruto = n
        usados |= {c for m, _, c in cred + deb if vale(m)}
        notas.append(
            f"Hora extra ({_soma(cred_v)}) compensada com desconto ({_soma(deb_v)}): "
            + ("os valores se anulam." if n == 0 else
               f"saldo de {abs(n)} min de {'hora extra' if n > 0 else 'desconto'}.")
        )
        net = fecha(abs(n), 1 if n > 0 else -1) if n else 0
        formula = f"{_soma(cred_v)} − {_soma(deb_v)}"

    for m, nome, c in cred + deb:
        if m > 0 and not vale(m) and c not in usados:
            notas.append(f"{nome.capitalize()} de {m} min: abaixo de {minimo} min, não conta sozinha.")
    return Saldo(net, formula, notas, bruto, usados)


@dataclass
class Resultado:
    duracao: int
    valor_minuto: float
    saldo: int
    ajuste: float
    valor_final: float
    linhas: list = field(default_factory=list)
    conclusao: str = ""
    eventos: Eventos | None = None
    desconto_intervalo_min: int = 0
    valor_minuto_manual: float | None = None

    @property
    def texto_completo(self) -> str:
        return "\n".join(self.linhas + [self.conclusao])

    def to_dict(self) -> dict:
        """Serializa o resultado para uso em APIs JSON."""
        return {
            "duracao": self.duracao,
            "valor_minuto": self.valor_minuto,
            "saldo": self.saldo,
            "ajuste": self.ajuste,
            "valor_final": self.valor_final,
            "desconto_intervalo_min": self.desconto_intervalo_min,
            "valor_minuto_manual": self.valor_minuto_manual,
            "linhas": self.linhas,
            "conclusao": self.conclusao,
            "texto_completo": self.texto_completo,
            "eventos": asdict(self.eventos) if self.eventos else None,
        }


def _descrever_lado(ev: Eventos, lado: str, vm: float, modo: str, minimo: int,
                    s: Saldo, mostrar_valor: bool) -> str:
    if lado == "entrada":
        if ev.atraso_entrada:
            m, chave, texto = ev.atraso_entrada, "atraso_entrada", f"chegou {ev.atraso_entrada} min atrasado"
            sinal = "-"
        elif ev.cedo_entrada:
            m, chave, texto = ev.cedo_entrada, "cedo_entrada", f"chegou {ev.cedo_entrada} min mais cedo"
            sinal = "+"
        else:
            return "chegou no horário"
    else:
        if ev.extra_saida:
            m, chave, texto = ev.extra_saida, "extra_saida", f"saiu {ev.extra_saida} min mais tarde"
            sinal = "+"
        elif ev.cedo_saida:
            m, chave, texto = ev.cedo_saida, "cedo_saida", f"saiu {ev.cedo_saida} min mais cedo"
            sinal = "-"
        else:
            return "saiu no horário"

    if modo == "desconto" and chave in ("cedo_entrada", "extra_saida"):
        return f"{texto} (não contabilizado na modalidade somente desconto)"
    if m < minimo:
        if chave in s.usados:
            return texto
        return f"{texto} (abaixo de {minimo} min, não contabilizado)"
    if mostrar_valor:
        return f"{texto} ({sinal}{brl(m * vm)})"
    return texto


def _descrever_conclusao(ev: Eventos, s: Saldo, vm: float, ajuste: float,
                         modo: str, minimo: int) -> str:
    if not (ev.atraso_entrada or ev.cedo_entrada or ev.extra_saida or ev.cedo_saida):
        return "Médico chegou no horário e saiu no horário. Sem acréscimo nem desconto."

    contados = sum(
        1 for c, _ in CREDITOS + DEBITOS
        if getattr(ev, c) >= minimo and not (modo == "desconto" and c in ("cedo_entrada", "extra_saida"))
    )
    mostrar_valor = contados >= 2
    ent = _descrever_lado(ev, "entrada", vm, modo, minimo, s, mostrar_valor)
    sai = _descrever_lado(ev, "saida", vm, modo, minimo, s, mostrar_valor)

    detalhe = ""
    if s.formula:
        if s.minutos > 0:
            tipo = "de hora extra"
            sufixo = f" = {s.minutos} min {tipo}" if ("+" in s.formula or "−" in s.formula) else ""
        elif s.minutos < 0:
            tipo = "de desconto"
            sufixo = f" = {-s.minutos} min {tipo}" if ("+" in s.formula or "−" in s.formula) else ""
        else:
            if s.saldo_bruto != 0:
                sufixo = f" = saldo de {abs(s.saldo_bruto)} min, abaixo do mínimo de {minimo} min"
            else:
                sufixo = " = os valores se anulam"
        detalhe = f" ({s.formula}{sufixo})"

    if s.minutos > 0:
        desfecho = f"Valor adicionado de {brl(ajuste)}."
    elif s.minutos < 0:
        desfecho = f"Desconto de {brl(-ajuste)}."
    else:
        desfecho = "Sem acréscimo nem desconto."

    return f"Médico {ent} e {sai}{detalhe}. {desfecho}"


def calcular_plantao(valor: float, esc_ent: str, esc_sai: str, real_ent: str, real_sai: str,
                     modo: str = "completo", minimo: int = MINIMO_PADRAO,
                     minimo_no_saldo: bool = True, desconto_intervalo_min: int = 0,
                     valor_minuto_manual: float | None = None) -> Resultado:
    """Calcula o resultado financeiro e o relatório detalhado do plantão."""
    if valor < 0:
        raise ValueError("O valor do plantão não pode ser negativo.")
    if desconto_intervalo_min < 0:
        raise ValueError("O desconto de intervalo não pode ser negativo.")
    if valor_minuto_manual is not None and valor_minuto_manual < 0:
        raise ValueError("O valor do minuto não pode ser negativo.")

    ev = calcular_eventos(esc_ent, esc_sai, real_ent, real_sai)
    if desconto_intervalo_min >= ev.duracao:
        raise ValueError("O desconto de intervalo deve ser menor que a duração do plantão.")
    duracao_trabalhada = ev.duracao - desconto_intervalo_min
    ev.duracao = duracao_trabalhada

    s = calcular_saldo(ev, modo, minimo, minimo_no_saldo)
    vm = valor_minuto_manual if valor_minuto_manual is not None else (valor / duracao_trabalhada)
    ajuste = s.minutos * vm

    def detalhe_linha(m: int, chave: str) -> str:
        if modo == "desconto" and chave in ("cedo_entrada", "extra_saida"):
            return " (não contabilizado nesta modalidade)"
        if m < minimo:
            if chave in s.usados:
                alvo = "da hora extra" if chave in ("atraso_entrada", "cedo_saida") else "do desconto"
                return f" (abaixo de {minimo} min, mas abate {alvo})"
            return f" (abaixo de {minimo} min, não conta sozinho)"
        return f" (equivale a {brl(m * vm)})"

    if ev.atraso_entrada:
        entrada = f"chegou {ev.atraso_entrada} min atrasado{detalhe_linha(ev.atraso_entrada, 'atraso_entrada')}"
    elif ev.cedo_entrada:
        entrada = f"chegou {ev.cedo_entrada} min mais cedo{detalhe_linha(ev.cedo_entrada, 'cedo_entrada')}"
    else:
        entrada = "chegou no horário"

    if ev.extra_saida:
        saida = f"saiu {ev.extra_saida} min mais tarde{detalhe_linha(ev.extra_saida, 'extra_saida')}"
    elif ev.cedo_saida:
        saida = f"saiu {ev.cedo_saida} min mais cedo{detalhe_linha(ev.cedo_saida, 'cedo_saida')}"
    else:
        saida = "saiu no horário"

    linhas = []
    if valor_minuto_manual is not None:
        linhas.append(f"Valor do minuto editado manualmente: {brl(vm)}.")
    if desconto_intervalo_min > 0:
        horas_trab = f"{duracao_trabalhada / 60:.1f}".replace(".", ",")
        linhas.append(
            f"Almoço desconsiderado: {desconto_intervalo_min} min "
            f"(horas trabalhadas: {horas_trab} h / {duracao_trabalhada} min)."
        )
    linhas.extend([f"Entrada: {entrada}.", f"Saída: {saida}."] + s.notas)
    conclusao = _descrever_conclusao(ev, s, vm, ajuste, modo, minimo)
    return Resultado(
        duracao=duracao_trabalhada,
        valor_minuto=vm,
        saldo=s.minutos,
        ajuste=ajuste,
        valor_final=valor + ajuste,
        linhas=linhas,
        conclusao=conclusao,
        eventos=ev,
        desconto_intervalo_min=desconto_intervalo_min,
        valor_minuto_manual=valor_minuto_manual,
    )


def horas_para_minutos(horas: int, minutos: int = 0) -> int:
    """Converte horas e minutos em total de minutos."""
    if horas < 0 or minutos < 0:
        raise ValueError("Horas e minutos não podem ser negativos.")
    return horas * 60 + minutos


def intervalo_minutos(inicio: str, fim: str) -> int:
    """Calcula a duração em minutos entre dois horários HH:MM (suporta virada de dia)."""
    return (para_minutos(fim) - para_minutos(inicio)) % 1440 or 1440
