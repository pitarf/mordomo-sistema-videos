"""Banco SQLite local: levas, vídeos, versões e fila. Um usuário, sem servidor de banco."""
import json
import os
import random
import sqlite3
import threading
import uuid
from datetime import datetime, timezone

from .estilos import ESTILO_PADRAO, exigir_estilo_ativo, normalizar_estilo

_lock = threading.Lock()


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


PALAVRAS_LEVA = ["Neblina", "Farol", "Cometa", "Maré", "Vulcão", "Órbita",
                 "Relâmpago", "Cais", "Aurora", "Deserto", "Lagoa", "Trilha"]


def nome_aleatorio_leva() -> str:
    return f"Projeto {random.choice(PALAVRAS_LEVA)} {random.randint(10, 99)}"


class Banco:
    def __init__(self, caminho: str):
        os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
        self.caminho = caminho
        with self._conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS levas (
                id TEXT PRIMARY KEY, nome TEXT NOT NULL, criado_em TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS videos (
                id TEXT PRIMARY KEY, leva_id TEXT NOT NULL REFERENCES levas(id),
                ideia TEXT NOT NULL, roteiro TEXT DEFAULT '', duracao_s REAL DEFAULT 60,
                personagens TEXT DEFAULT '', cenario TEXT DEFAULT '', tom TEXT DEFAULT '',
                nao_pode_faltar TEXT DEFAULT '', evitar TEXT DEFAULT '',
                titulo TEXT DEFAULT '', legenda INTEGER DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'na-fila', detalhe_status TEXT DEFAULT '',
                plano_json TEXT DEFAULT '', custo_estimado REAL DEFAULT 0,
                custo_real REAL, criado_em TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS versoes (
                id TEXT PRIMARY KEY, video_id TEXT NOT NULL REFERENCES videos(id),
                numero INTEGER NOT NULL, arquivo TEXT NOT NULL, folha TEXT DEFAULT '',
                origem TEXT NOT NULL, trecho_inicio REAL, trecho_fim REAL,
                prompt_alteracao TEXT DEFAULT '', beats_afetados TEXT DEFAULT '[]',
                custo_estimado REAL DEFAULT 0, custo_real REAL,
                criado_em TEXT NOT NULL);
            """)
            colunas = [r[1] for r in c.execute("PRAGMA table_info(videos)")]
            if "estilo" not in colunas:
                c.execute("ALTER TABLE videos ADD COLUMN estilo TEXT "
                          f"DEFAULT '{ESTILO_PADRAO}'")
            if "custo_ia" not in colunas:
                c.execute("ALTER TABLE videos ADD COLUMN custo_ia REAL")
            # Parte 2: @ do perfil, marca d'água e descrição do post.
            for coluna, tipo in (("arroba", "TEXT DEFAULT ''"),
                                 ("marca_json", "TEXT DEFAULT ''"),
                                 ("descricao_post", "TEXT DEFAULT ''")):
                if coluna not in colunas:
                    c.execute(f"ALTER TABLE videos ADD COLUMN {coluna} {tipo}")
            colunas_leva = [r[1] for r in c.execute("PRAGMA table_info(levas)")]
            if "arroba" not in colunas_leva:
                c.execute("ALTER TABLE levas ADD COLUMN arroba TEXT DEFAULT ''")
            # Parte 2, editor em lote: vídeos enviados pelo usuário.
            c.executescript("""
            CREATE TABLE IF NOT EXISTS lotes (
                id TEXT PRIMARY KEY, leva_id TEXT DEFAULT '',
                usuario_id TEXT DEFAULT '',
                config_json TEXT DEFAULT '{}', foto_perfil TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'aguardando',
                detalhe_status TEXT DEFAULT '', criado_em TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS lote_itens (
                id TEXT PRIMARY KEY, lote_id TEXT NOT NULL REFERENCES lotes(id),
                ordem INTEGER NOT NULL, nome_original TEXT NOT NULL,
                arquivo_original TEXT NOT NULL, headline TEXT DEFAULT '',
                descricao_post TEXT DEFAULT '', crop_json TEXT DEFAULT '',
                crop_manual TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'aguardando',
                detalhe_status TEXT DEFAULT '', arquivo_final TEXT DEFAULT '',
                antes TEXT DEFAULT '', depois TEXT DEFAULT '',
                config_json TEXT DEFAULT '',
                criado_em TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS overlay_presets (
                id TEXT PRIMARY KEY, nome TEXT NOT NULL,
                config_json TEXT NOT NULL, criado_em TEXT NOT NULL);
            """)
            # Preset do lote ganha dono: comum só vê os dele, admin todos.
            # Legado sem dono ('') fica só para admin.
            colunas_preset = [r[1] for r in c.execute(
                "PRAGMA table_info(overlay_presets)")]
            if "usuario_id" not in colunas_preset:
                c.execute("ALTER TABLE overlay_presets ADD COLUMN "
                          "usuario_id TEXT DEFAULT ''")
            colunas_lotes = [r[1] for r in c.execute(
                "PRAGMA table_info(lotes)")]
            if "usuario_id" not in colunas_lotes:
                c.execute("ALTER TABLE lotes ADD COLUMN "
                          "usuario_id TEXT DEFAULT ''")
            colunas_lote = [r[1] for r in c.execute(
                "PRAGMA table_info(lote_itens)")]
            for coluna in ("transcricao", "variantes_json",
                           "transcricao_segmentos_json", "config_json"):
                if coluna not in colunas_lote:
                    c.execute(f"ALTER TABLE lote_itens ADD COLUMN "
                              f"{coluna} TEXT DEFAULT ''")
            c.commit()

    def _conn(self):
        conn = sqlite3.connect(self.caminho)
        conn.row_factory = sqlite3.Row
        return conn

    def _exec(self, sql, params=()):
        with _lock, self._conn() as c:
            cur = c.execute(sql, params)
            c.commit()
            return cur

    def _um(self, sql, params=()):
        with self._conn() as c:
            linha = c.execute(sql, params).fetchone()
            return dict(linha) if linha else None

    def _todos(self, sql, params=()):
        with self._conn() as c:
            return [dict(l) for l in c.execute(sql, params).fetchall()]

    # -- levas -------------------------------------------------------------
    def criar_leva(self, nome: str | None = None, arroba: str = "") -> dict:
        leva = {"id": uuid.uuid4().hex[:12], "nome": nome or nome_aleatorio_leva(),
                "criado_em": agora(), "arroba": arroba or ""}
        self._exec("INSERT INTO levas (id,nome,criado_em,arroba) "
                   "VALUES (:id,:nome,:criado_em,:arroba)", leva)
        return leva

    def atualizar_leva(self, leva_id, **campos):
        sets = ", ".join(f"{k}=?" for k in campos)
        self._exec(f"UPDATE levas SET {sets} WHERE id=?",
                   (*campos.values(), leva_id))

    def listar_levas(self):
        return self._todos(
            "SELECT l.*, COUNT(v.id) AS total_videos FROM levas l "
            "LEFT JOIN videos v ON v.leva_id=l.id GROUP BY l.id ORDER BY l.criado_em DESC")

    def obter_leva(self, leva_id):
        return self._um("SELECT * FROM levas WHERE id=?", (leva_id,))

    def renomear_leva(self, leva_id, nome):
        self._exec("UPDATE levas SET nome=? WHERE id=?", (nome.strip(), leva_id))

    # -- vídeos ------------------------------------------------------------
    def criar_video(self, leva_id, campos: dict, custo_estimado: float) -> dict:
        video = {
            "id": uuid.uuid4().hex[:12], "leva_id": leva_id,
            "ideia": campos["ideia"].strip(), "roteiro": campos.get("roteiro", ""),
            "duracao_s": float(campos.get("duracao_s") or 60),
            "personagens": campos.get("personagens", ""), "cenario": campos.get("cenario", ""),
            "tom": campos.get("tom", ""),
            "estilo": exigir_estilo_ativo(campos.get("estilo")), "nao_pode_faltar": campos.get("nao_pode_faltar", ""),
            "evitar": campos.get("evitar", ""), "titulo": campos.get("titulo", ""),
            "legenda": 1 if campos.get("legenda", True) else 0,
            "status": "na-fila", "detalhe_status": "", "plano_json": "",
            "custo_estimado": custo_estimado, "custo_real": None, "custo_ia": None, "criado_em": agora(),
            "arroba": campos.get("arroba", ""), "marca_json": campos.get("marca_json", ""),
            "descricao_post": campos.get("descricao_post", ""),
        }
        self._exec(
            "INSERT INTO videos (id,leva_id,ideia,roteiro,duracao_s,personagens,"
            "cenario,tom,estilo,nao_pode_faltar,evitar,titulo,legenda,status,"
            "detalhe_status,plano_json,custo_estimado,custo_real,custo_ia,criado_em,"
            "arroba,marca_json,descricao_post) "
            "VALUES (:id,:leva_id,:ideia,:roteiro,:duracao_s,:personagens,:cenario,"
            ":tom,:estilo,:nao_pode_faltar,:evitar,:titulo,:legenda,:status,:detalhe_status,"
            ":plano_json,:custo_estimado,:custo_real,:custo_ia,:criado_em,"
            ":arroba,:marca_json,:descricao_post)", video)
        return video

    def estado_levas(self) -> dict:
        """Contagens de levas/vídeos antigos e do Editor em lote."""
        def n(tabela):
            try:
                return self._um(f"SELECT COUNT(*) AS n FROM {tabela}")["n"]
            except Exception:
                return 0
        return {"levas": n("levas"), "videos": n("videos"),
                "versoes": n("versoes"), "lotes": n("lotes"),
                "lote_itens": n("lote_itens")}

    def resetar_levas(self) -> dict:
        """Zera levas, vídeos e versões antigos. Preserva o Editor em
        lote (lotes, itens e presets). Backup antes é de quem chama."""
        antes = self.estado_levas()
        with _lock, self._conn() as c:
            for tabela in ("versoes", "videos", "levas"):
                c.execute(f"DELETE FROM {tabela}")
            c.commit()
        return {"antes": antes, "depois": self.estado_levas()}

    def listar_videos(self, leva_id):
        return self._todos("SELECT * FROM videos WHERE leva_id=? ORDER BY criado_em", (leva_id,))

    def obter_video(self, video_id):
        return self._um("SELECT * FROM videos WHERE id=?", (video_id,))

    def atualizar_video(self, video_id, **campos):
        sets = ", ".join(f"{k}=?" for k in campos)
        self._exec(f"UPDATE videos SET {sets} WHERE id=?", (*campos.values(), video_id))

    def proximo_na_fila(self):
        return self._um("SELECT * FROM videos WHERE status='na-fila' ORDER BY criado_em LIMIT 1")

    # -- versões -----------------------------------------------------------
    def criar_versao(self, video_id, arquivo, folha="", origem="geracao",
                     trecho_inicio=None, trecho_fim=None, prompt_alteracao="",
                     beats_afetados=None, custo_estimado=0.0, custo_real=None) -> dict:
        atual = self._um("SELECT MAX(numero) AS m FROM versoes WHERE video_id=?", (video_id,))
        versao = {
            "id": uuid.uuid4().hex[:12], "video_id": video_id,
            "numero": (atual["m"] or 0) + 1, "arquivo": arquivo, "folha": folha,
            "origem": origem, "trecho_inicio": trecho_inicio, "trecho_fim": trecho_fim,
            "prompt_alteracao": prompt_alteracao,
            "beats_afetados": json.dumps(beats_afetados or []),
            "custo_estimado": custo_estimado, "custo_real": custo_real,
            "criado_em": agora(),
        }
        self._exec(
            "INSERT INTO versoes (id,video_id,numero,arquivo,folha,origem,"
            "trecho_inicio,trecho_fim,prompt_alteracao,beats_afetados,"
            "custo_estimado,custo_real,criado_em) VALUES (:id,:video_id,:numero,"
            ":arquivo,:folha,:origem,:trecho_inicio,:trecho_fim,:prompt_alteracao,"
            ":beats_afetados,:custo_estimado,:custo_real,:criado_em)", versao)
        return versao

    def listar_versoes(self, video_id):
        return self._todos(
            "SELECT * FROM versoes WHERE video_id=? ORDER BY numero", (video_id,))

    def versao_atual(self, video_id):
        return self._um(
            "SELECT * FROM versoes WHERE video_id=? ORDER BY numero DESC LIMIT 1", (video_id,))

    # -- editor em lote (parte 2) ------------------------------------------
    def criar_lote(self, config: dict, foto_perfil="", leva_id="",
                   usuario_id="") -> dict:
        lote = {"id": uuid.uuid4().hex[:12], "leva_id": leva_id,
                "usuario_id": usuario_id or "",
                "config_json": json.dumps(config, ensure_ascii=False),
                "foto_perfil": foto_perfil, "status": "aguardando",
                "detalhe_status": "", "criado_em": agora()}
        self._exec("INSERT INTO lotes (id,leva_id,usuario_id,config_json,foto_perfil,"
                   "status,detalhe_status,criado_em) VALUES "
                   "(:id,:leva_id,:usuario_id,:config_json,:foto_perfil,:status,"
                   ":detalhe_status,:criado_em)", lote)
        return lote

    def obter_lote(self, lote_id):
        return self._um("SELECT * FROM lotes WHERE id=?", (lote_id,))

    def listar_lotes(self, usuario_id="", admin=False):
        # Comum só os dele (legado sem dono é só do admin); admin todos.
        if not admin:
            return self._todos(
                "SELECT * FROM lotes WHERE usuario_id=? ORDER BY criado_em DESC",
                (usuario_id or "\0sem-dono",))
        return self._todos("SELECT * FROM lotes ORDER BY criado_em DESC")

    def atualizar_lote(self, lote_id, **campos):
        sets = ", ".join(f"{k}=?" for k in campos)
        self._exec(f"UPDATE lotes SET {sets} WHERE id=?",
                   (*campos.values(), lote_id))

    def criar_lote_item(self, lote_id, ordem, nome_original,
                        arquivo_original, headline="",
                        transcricao="") -> dict:
        item = {"id": uuid.uuid4().hex[:12], "lote_id": lote_id,
                "ordem": ordem, "nome_original": nome_original,
                "arquivo_original": arquivo_original, "headline": headline,
                "descricao_post": "", "crop_json": "", "crop_manual": "",
                "status": "aguardando", "detalhe_status": "",
                "arquivo_final": "", "antes": "", "depois": "",
                "transcricao": transcricao, "variantes_json": "",
                "criado_em": agora()}
        self._exec("INSERT INTO lote_itens (id,lote_id,ordem,nome_original,"
                   "arquivo_original,headline,descricao_post,crop_json,"
                   "crop_manual,status,detalhe_status,arquivo_final,antes,"
                   "depois,transcricao,variantes_json,criado_em) VALUES "
                   "(:id,:lote_id,:ordem,"
                   ":nome_original,:arquivo_original,:headline,"
                   ":descricao_post,:crop_json,:crop_manual,:status,"
                   ":detalhe_status,:arquivo_final,:antes,:depois,"
                   ":transcricao,:variantes_json,:criado_em)",
                   item)
        return item

    def listar_lote_itens(self, lote_id):
        return self._todos("SELECT * FROM lote_itens WHERE lote_id=? "
                           "ORDER BY ordem", (lote_id,))

    def obter_lote_item(self, item_id):
        return self._um("SELECT * FROM lote_itens WHERE id=?", (item_id,))

    def atualizar_lote_item(self, item_id, **campos):
        sets = ", ".join(f"{k}=?" for k in campos)
        self._exec(f"UPDATE lote_itens SET {sets} WHERE id=?",
                   (*campos.values(), item_id))

    def apagar_lote(self, lote_id):
        """Limpar fila: apaga itens e lote do banco (arquivos na web)."""
        self._exec("DELETE FROM lote_itens WHERE lote_id=?", (lote_id,))
        self._exec("DELETE FROM lotes WHERE id=?", (lote_id,))

    # -- pré-definições do Criador de Overlay (até 7, como nos prints) --
    MAX_PRESETS_OVERLAY = 7

    def listar_presets_overlay(self, usuario_id="", admin=None):
        if admin is None:
            admin = not usuario_id
        if not admin:
            return self._todos(
                "SELECT * FROM overlay_presets WHERE usuario_id=? "
                "ORDER BY criado_em", (usuario_id or "\0sem-dono",))
        return self._todos("SELECT * FROM overlay_presets "
                           "ORDER BY criado_em")

    def salvar_preset_overlay(self, nome, config, usuario_id=""):
        nome = (nome or "").strip()[:60] or "Overlay"
        dono = usuario_id or ""
        existente = self._um(
            "SELECT * FROM overlay_presets WHERE nome=? AND usuario_id=?",
            (nome, dono))
        dados = json.dumps(config, ensure_ascii=False)
        if existente:
            self._exec("UPDATE overlay_presets SET config_json=? WHERE id=?",
                       (dados, existente["id"]))
            return {**existente, "config_json": dados}
        total = self._um(
            "SELECT COUNT(*) AS n FROM overlay_presets WHERE usuario_id=?",
            (dono,))["n"]
        if total >= self.MAX_PRESETS_OVERLAY:
            raise ValueError(
                f"máximo de {self.MAX_PRESETS_OVERLAY} pré-definições; "
                "apague uma para salvar outra")
        preset = {"id": uuid.uuid4().hex[:12], "nome": nome,
                  "config_json": dados, "criado_em": agora(),
                  "usuario_id": dono}
        self._exec("INSERT INTO overlay_presets (id,nome,config_json,"
                   "criado_em,usuario_id) VALUES (:id,:nome,:config_json,"
                   ":criado_em,:usuario_id)", preset)
        return preset

    def apagar_preset_overlay(self, preset_id, usuario_id="", admin=False):
        if admin:
            cur = self._exec("DELETE FROM overlay_presets WHERE id=?",
                             (preset_id,))
        else:
            cur = self._exec(
                "DELETE FROM overlay_presets WHERE id=? AND usuario_id=?",
                (preset_id, usuario_id or "\0sem-dono"))
        return cur.rowcount > 0
