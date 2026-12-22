"""Envio do relatório semanal do Market Intelligence (MKI-33).

Os destinatários NÃO moram mais no ``.env`` (``PPTX_RECIPIENTS``): vêm do cadastro único de alertas da suíte
(PTF-484), alerta ``MI_RELATORIO_SEMANAL``. A regra é a mesma das outras DAGs:

1. ``GET /api/v1/alertas/destinatarios?chave=MI_RELATORIO_SEMANAL`` diz se o alerta está ligado e quem recebe;
2. ligado e com destinatário: envia o PPTX em anexo (``utils.notify.send_email``); senão não envia;
3. registra a execução (``POST /api/v1/alertas/<codigo>/execucoes``), idempotente por ``dag_id/run_id/codigo``.

O PPTX é gerado sempre; só o envio depende do cadastro. Quem faz as chamadas é injetado (``get``, ``post``,
``enviador``), então o módulo é testável sem Airflow. Compatível com Python 3.8.
"""
import os
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

CODIGO_ALERTA = "MI_RELATORIO_SEMANAL"
DAG_ID = "nexus.marketintelligence.powerpoint"
CAMINHO_DESTINATARIOS = "/api/v1/alertas/destinatarios"
CODIGO_NAO_CADASTRADO = "ALERTA_NAO_CADASTRADO"
LIMITE_ERRO = 1900


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


def execucao_externa(dag_id: str, run_id: str, codigo: str) -> str:
    """Chave de idempotência: a mesma run grava uma vez por alerta."""
    return f"{dag_id}/{run_id}/{codigo}"


def montar_email(caminho: str, data: str) -> Dict[str, str]:
    """Assunto e corpo HTML do e-mail do relatório."""
    return {
        "assunto": f"Market Intelligence -- Relatório Semanal {data}",
        "html": (
            f"<p>Prezados,</p><p>Segue o relatório semanal de Market Intelligence de {data}.</p>"
            "<p>Atenciosamente,<br>Sistema Market Intelligence -- TI/Sistemas</p>"
        ),
    }


def _importar_cliente():  # pragma: no cover - só existe dentro do Airflow
    from utils import nexus_api
    from utils.notify import send_email
    return nexus_api, send_email


def enviar_e_registrar(
    caminho: str,
    run_id: str,
    data: str,
    origem: str = "agendada",
    get: Optional[Callable[..., Dict[str, Any]]] = None,
    post: Optional[Callable[..., Dict[str, Any]]] = None,
    enviador: Optional[Callable[..., bool]] = None,
    agora: Callable[[], str] = _agora,
    erro_nao_cadastrado: Optional[type] = None,
) -> Dict[str, Any]:
    """Consulta o cadastro, envia o PPTX se couber e registra a execução. Levanta se o envio falhar."""
    if get is None or post is None or enviador is None:
        nexus_api, send_email = _importar_cliente()
        get = get or nexus_api.get_json
        post = post or nexus_api.post_json
        enviador = enviador or send_email
        erro_nao_cadastrado = erro_nao_cadastrado or nexus_api.NexusApiError
    iniciado = agora()
    registro: Dict[str, Any] = {
        "origem": origem, "iniciadoEm": iniciado, "execucaoExterna": execucao_externa(DAG_ID, run_id, CODIGO_ALERTA),
        "ocorrenciasQtd": 1, "destinatariosQtd": 0, "enviadosQtd": 0, "destinatarios": [],
        "resumo": {"arquivo": os.path.basename(caminho)},
    }
    erro: Optional[str] = None
    try:
        dados = (get(CAMINHO_DESTINATARIOS, {"chave": CODIGO_ALERTA}).get("data")) or {}
    except Exception as exc:  # noqa: BLE001
        if erro_nao_cadastrado and getattr(exc, "code", None) == CODIGO_NAO_CADASTRADO:
            print(f"[mi_powerpoint] alerta {CODIGO_ALERTA} nao cadastrado (migracao 315 pendente): email nao enviado.")
            return {"situacao": "nao_cadastrado"}
        raise
    emails: List[str] = [str(e).strip() for e in (dados.get("emails") or []) if e and str(e).strip()]
    registro["destinatariosQtd"] = len(emails)
    if not dados.get("ligado", False):
        registro["situacao"] = "desligado"
    elif not emails:
        registro["situacao"] = "sem_destinatario"
    else:
        registro["destinatarios"] = emails
        email = montar_email(caminho, data)
        try:
            entregue = enviador(subject=email["assunto"], html_body=email["html"], to=emails, dag_id=DAG_ID, files=[caminho])
        except Exception as exc:  # noqa: BLE001
            entregue, erro = False, str(exc)
        if entregue:
            registro.update(situacao="enviado", enviadosQtd=len(emails))
        else:
            registro["situacao"] = "falha"
            erro = erro or f"não entregue a {len(emails)} destinatário(s)"
    if erro:
        registro["erro"] = erro[:LIMITE_ERRO]
    registro["concluidoEm"] = agora()
    # Registrada mesmo na falha: a tela de alertas mostra a última execução.
    post(f"/api/v1/alertas/{CODIGO_ALERTA}/execucoes", registro)
    print(f"[mi_powerpoint] {CODIGO_ALERTA}: {registro['situacao']} (destinatarios={len(emails)}, enviados={registro['enviadosQtd']})")
    if registro["situacao"] == "falha":
        raise RuntimeError(f"Envio do relatorio semanal falhou: {registro.get('erro')}")
    return {"situacao": registro["situacao"]}
