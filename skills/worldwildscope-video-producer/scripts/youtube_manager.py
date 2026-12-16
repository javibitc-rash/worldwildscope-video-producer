"""YouTube Data API v3 authentication and video upload manager."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

_SCRIPT_PARENT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = Path.cwd() if "skills" in Path(__file__).resolve().parts else _SCRIPT_PARENT
CREDENTIALS_DIR = PROJECT_ROOT / "credentials"
DEFAULT_TOKEN_PATH = CREDENTIALS_DIR / "token.json"

COMMENT_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"

SCOPES = [
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    COMMENT_SCOPE,
    ANALYTICS_SCOPE,
]


def find_client_secret(explicit_path: Path | None = None) -> Path:
    """Locate the OAuth client_secret JSON file."""
    if explicit_path:
        if not explicit_path.is_file():
            raise FileNotFoundError(f"No se encontró el archivo de credenciales: {explicit_path}")
        return explicit_path

    preferred = CREDENTIALS_DIR / "client_secret.json"
    if preferred.is_file():
        return preferred

    if CREDENTIALS_DIR.is_dir():
        matches = sorted(CREDENTIALS_DIR.glob("client_secret*.json"))
        if matches:
            return matches[0]

    raise FileNotFoundError(
        f"No se encontró 'client_secret.json' (ni 'client_secret*.json') en {CREDENTIALS_DIR}.\n"
        "Descarga el JSON de credenciales OAuth (Aplicación de escritorio) desde Google Cloud Console "
        "y guárdalo en esa carpeta."
    )


def get_credentials(
    client_secret_path: Path | None = None,
    token_path: Path = DEFAULT_TOKEN_PATH,
    interactive: bool = True,
    reset: bool = False,
    require_all_scopes: bool = False,
) -> Credentials:
    """Load, refresh, or interactively obtain OAuth 2.0 credentials."""
    if reset and token_path.exists():
        token_path.unlink()
        print(f"Token anterior eliminado: {token_path}")

    creds: Credentials | None = None
    if token_path.is_file():
        # Read without forcing SCOPES so creds.has_scopes() reflects what is actually authorized.
        creds = Credentials.from_authorized_user_file(str(token_path))

    if creds and require_all_scopes and not creds.has_scopes(SCOPES):
        if interactive:
            print(
                "El token actual no incluye todos los permisos requeridos "
                "(comentarios y/o YouTube Analytics). Se solicitará nueva autorización."
            )
            creds = None

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except Exception as exc:
            print(f"No se pudo refrescar el token ({exc}). Se requiere nueva autenticación.")
            creds = None

    if not interactive:
        raise RuntimeError(
            "No hay un token válido. Ejecuta 'auth' para iniciar sesión con tu cuenta de Google."
        )

    secret_file = find_client_secret(client_secret_path)
    flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), SCOPES)
    print("\nSe abrirá el navegador para autorizar tu canal de YouTube.")
    print("IMPORTANTE: Inicia sesión con tu cuenta principal de Google y selecciona el canal deseado.\n")
    creds = flow.run_local_server(port=0, prompt="select_account consent")

    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    print(f"Token guardado en: {token_path}")
    return creds


def build_youtube_client(creds: Credentials) -> Any:
    """Build an authenticated YouTube Data API v3 client."""
    return build("youtube", "v3", credentials=creds)


def build_analytics_client(creds: Credentials) -> Any:
    """Build an authenticated YouTube Analytics API v2 client."""
    return build("youtubeAnalytics", "v2", credentials=creds)


def fetch_channel_info(youtube: Any) -> dict[str, Any] | None:
    """Return metadata for the authenticated user's YouTube channel."""
    response = youtube.channels().list(part="snippet,statistics", mine=True).execute()
    items = response.get("items", [])
    return items[0] if items else None


def print_channel_info(channel: dict[str, Any] | None) -> None:
    """Display connected YouTube channel details."""
    if not channel:
        print("ADVERTENCIA: La cuenta autenticada no tiene un canal de YouTube creado.")
        return

    snippet = channel.get("snippet", {})
    stats = channel.get("statistics", {})
    print("\n=== Canal de YouTube conectado ===")
    print(f"  Nombre:       {snippet.get('title', 'N/A')}")
    print(f"  Handle:       {snippet.get('customUrl', 'N/A')}")
    print(f"  Channel ID:   {channel.get('id', 'N/A')}")
    print(f"  Suscriptores: {stats.get('subscriberCount', 'N/A')}")
    print(f"  Videos:       {stats.get('videoCount', 'N/A')}")
    print("==================================\n")


def cmd_auth(args: argparse.Namespace) -> int:
    """Authenticate (or re-authenticate) and verify the target YouTube channel."""
    secret_path = Path(args.client_secret) if args.client_secret else None
    creds = get_credentials(
        client_secret_path=secret_path,
        token_path=Path(args.token),
        interactive=True,
        reset=args.reset,
    )
    youtube = build_youtube_client(creds)
    channel = fetch_channel_info(youtube)
    print_channel_info(channel)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Check current authentication status and display connected channel."""
    token_path = Path(args.token)
    if not token_path.is_file():
        print(f"No hay sesión activa (no existe {token_path}).")
        try:
            secret = find_client_secret(Path(args.client_secret) if args.client_secret else None)
            print(f"Credenciales encontradas: {secret}")
            print("Ejecuta el comando 'auth' para iniciar sesión y vincular tu canal.")
        except FileNotFoundError as exc:
            print(str(exc))
        return 1

    creds = get_credentials(
        client_secret_path=Path(args.client_secret) if args.client_secret else None,
        token_path=token_path,
        interactive=False,
    )
    youtube = build_youtube_client(creds)
    channel = fetch_channel_info(youtube)
    print_channel_info(channel)
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    """Upload a video (and optional thumbnail) to the authenticated YouTube channel."""
    video_path = Path(args.video)
    if not video_path.is_file():
        print(f"Error: No se encontró el archivo de video: {video_path}", file=sys.stderr)
        return 1

    description = args.description or ""
    if args.description_file:
        desc_path = Path(args.description_file)
        if not desc_path.is_file():
            print(f"Error: No se encontró el archivo de descripción: {desc_path}", file=sys.stderr)
            return 1
        description = desc_path.read_text(encoding="utf-8")

    title = args.title or video_path.stem
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []

    status_body: dict[str, Any] = {
        "privacyStatus": "private" if args.publish_at else args.privacy,
        "selfDeclaredMadeForKids": args.made_for_kids,
    }
    if args.publish_at:
        status_body["publishAt"] = args.publish_at

    body: dict[str, Any] = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "categoryId": args.category,
        },
        "status": status_body,
    }
    if tags:
        body["snippet"]["tags"] = tags

    creds = get_credentials(
        client_secret_path=Path(args.client_secret) if args.client_secret else None,
        token_path=Path(args.token),
        interactive=True,
    )
    youtube = build_youtube_client(creds)

    channel = fetch_channel_info(youtube)
    print_channel_info(channel)

    print(f"Subiendo video: {video_path}")
    print(f"Título:         {body['snippet']['title']}")
    print(f"Privacidad:     {status_body['privacyStatus']}")
    if args.publish_at:
        print(f"Programado:     {args.publish_at}")

    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"Progreso de subida: {pct}%")

    video_id = response["id"]
    print(f"\nVideo subido correctamente! ID: {video_id}")
    print(f"URL: https://www.youtube.com/watch?v={video_id}")

    if args.thumbnail:
        thumb_path = Path(args.thumbnail)
        if not thumb_path.is_file():
            print(f"Advertencia: No se encontró la miniatura: {thumb_path}", file=sys.stderr)
        else:
            print(f"Subiendo miniatura: {thumb_path}")
            try:
                youtube.thumbnails().set(
                    videoId=video_id,
                    media_body=MediaFileUpload(str(thumb_path)),
                ).execute()
                print("Miniatura actualizada correctamente.")
            except HttpError as thumb_err:
                if thumb_err.resp.status == 403:
                    print(
                        "Advertencia: El video se subió, pero YouTube no permitió subir la miniatura "
                        "personalizada (403). Verifica tu número de teléfono en YouTube Studio -> "
                        "Configuración -> Canal -> Elegibilidad para funciones -> Funciones intermedias.",
                        file=sys.stderr,
                    )
                else:
                    raise

    return 0


def cmd_set_privacy(args: argparse.Namespace) -> int:
    """Update the privacy status of an existing YouTube video."""
    creds = get_credentials(
        client_secret_path=Path(args.client_secret) if args.client_secret else None,
        token_path=Path(args.token),
        interactive=True,
    )
    youtube = build_youtube_client(creds)
    response = (
        youtube.videos()
        .update(
            part="status",
            body={
                "id": args.video_id,
                "status": {
                    "privacyStatus": args.privacy,
                    "selfDeclaredMadeForKids": False,
                },
            },
        )
        .execute()
    )
    new_status = response.get("status", {}).get("privacyStatus", args.privacy)
    print(f"Privacidad actualizada: https://www.youtube.com/watch?v={args.video_id} -> {new_status}")
    return 0


def cmd_comment(args: argparse.Namespace) -> int:
    """Post a top-level comment on an existing public YouTube video."""
    text = args.text or ""
    if args.text_file:
        text_path = Path(args.text_file)
        if not text_path.is_file():
            raise FileNotFoundError(f"No se encontró el archivo de comentario: {text_path}")
        text = text_path.read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        raise ValueError("Debes indicar --text o --text-file con un comentario no vacío.")

    creds = get_credentials(
        client_secret_path=Path(args.client_secret) if args.client_secret else None,
        token_path=Path(args.token),
        interactive=not args.no_interactive,
        require_all_scopes=True,
    )
    if not creds.has_scopes([COMMENT_SCOPE]):
        print(
            "Error: El token actual no tiene el permiso 'youtube.force-ssl' requerido para comentar. "
            "Ejecuta '.venv\\Scripts\\python.exe scripts\\youtube_manager.py auth --reset' para re-autorizar.",
            file=sys.stderr,
        )
        return 1

    youtube = build_youtube_client(creds)
    response = (
        youtube.commentThreads()
        .insert(
            part="snippet",
            body={
                "snippet": {
                    "videoId": args.video_id,
                    "topLevelComment": {"snippet": {"textOriginal": text}},
                }
            },
        )
        .execute()
    )
    comment_id = response.get("id", "?")
    print(f"Comentario publicado en: https://www.youtube.com/watch?v={args.video_id}")
    print(f"Comment ID: {comment_id}")
    print(f"Texto:      {text}")
    print(
        "Nota: YouTube Data API v3 no permite fijar comentarios por código; "
        "fíjalo en 1 clic desde YouTube Studio si lo deseas."
    )
    return 0


def _format_iso_duration(iso_dur: str) -> str:
    """Format ISO-8601 duration like PT1M7S into 1:07."""
    import re

    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_dur or "")
    if not m:
        return iso_dur or "?"
    h, mins, secs = (int(x or 0) for x in m.groups())
    if h:
        return f"{h}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _fetch_recent_videos(youtube: Any, limit: int) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Fetch authenticated channel details and its most recent uploaded videos."""
    ch_resp = youtube.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()
    items = ch_resp.get("items", [])
    if not items:
        return None, []
    channel = items[0]
    uploads_id = channel.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not uploads_id:
        return channel, []

    pl_resp = youtube.playlistItems().list(
        part="contentDetails", playlistId=uploads_id, maxResults=min(max(limit, 1), 50)
    ).execute()
    vid_ids = [it["contentDetails"]["videoId"] for it in pl_resp.get("items", [])]
    if not vid_ids:
        return channel, []

    v_resp = youtube.videos().list(
        part="snippet,statistics,contentDetails,status", id=",".join(vid_ids)
    ).execute()
    videos = v_resp.get("items", [])
    videos.sort(key=lambda v: v.get("snippet", {}).get("publishedAt", ""), reverse=True)
    return channel, videos


def _query_analytics_videos(
    analytics: Any, start_date: str, end_date: str, limit: int
) -> tuple[dict[str, dict[str, float]], str | None]:
    """Query per-video retention and engagement metrics from YouTube Analytics API v2."""
    try:
        resp = analytics.reports().query(
            ids="channel==MINE",
            startDate=start_date,
            endDate=end_date,
            metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,subscribersGained,shares",
            dimensions="video",
            sort="-views",
            maxResults=limit,
        ).execute()
    except HttpError as err:
        return {}, f"YouTube Analytics API error ({err.resp.status}): {err._get_reason()}"

    cols = [c["name"] for c in resp.get("columnHeaders", [])]
    out: dict[str, dict[str, float]] = {}
    for row in resp.get("rows", []):
        mapped = dict(zip(cols, row))
        vid = str(mapped.get("video", ""))
        if vid:
            out[vid] = {k: float(v) for k, v in mapped.items() if k != "video"}
    return out, None


def _query_retention_milestones(
    analytics: Any, video_id: str, start_date: str, end_date: str
) -> dict[str, float] | None:
    """Return audienceWatchRatio at ~5% (hook), ~50% (re-hook), and ~95% (end)."""
    try:
        resp = analytics.reports().query(
            ids="channel==MINE",
            startDate=start_date,
            endDate=end_date,
            metrics="audienceWatchRatio",
            dimensions="elapsedVideoTimeRatio",
            filters=f"video=={video_id}",
        ).execute()
    except HttpError:
        return None

    rows = resp.get("rows", [])
    if not rows:
        return None
    pts = [(float(r[0]), float(r[1]) * 100.0) for r in rows]

    def nearest(target: float) -> float:
        return round(min(pts, key=lambda p: abs(p[0] - target))[1], 1)

    return {"hook_5pct": nearest(0.05), "mid_50pct": nearest(0.50), "end_95pct": nearest(0.95)}


def _format_analytics_markdown(
    channel: dict[str, Any],
    rows: list[dict[str, Any]],
    has_analytics: bool,
    analytics_note: str | None,
    start_date: str,
    end_date: str,
    existing_text: str | None,
) -> str:
    """Build a structured Markdown snapshot preserving user/TikTok notes."""
    snippet = channel.get("snippet", {})
    stats = channel.get("statistics", {})
    sum_views = sum(r["views"] for r in rows)
    total_views = max(int(stats.get("viewCount", 0) or 0), sum_views)

    channel_title = snippet.get("title", "YouTube Channel").strip() or "YouTube Channel"

    lines = [
        f"# Métricas y Aprendizajes — {channel_title}",
        "",
        f"- **Última actualización:** `{date.today().isoformat()}` (ventana Analytics: `{start_date}` -> `{end_date}`)",
        f"- **Canal:** {snippet.get('title', 'N/A').strip()} (`{snippet.get('customUrl', 'N/A')}`, ID `{channel.get('id', 'N/A')}`)",
        f"- **Suscriptores:** `{stats.get('subscriberCount', '0')}` · **Videos listados:** `{len(rows)}` · **Vistas acumuladas (muestra):** `{total_views:,}`",
        f"- **Permiso YouTube Analytics (`yt-analytics.readonly`):** `{'ACTIVO' if has_analytics else 'PENDIENTE — ejecutar auth --reset'}`",
    ]
    if analytics_note:
        lines.append(f"- **Nota API Analytics:** {analytics_note}")

    lines += [
        "",
        "## Rendimiento en YouTube Shorts",
        "",
        "| Título | ID | Duración | Vistas | Likes | % Like | Coment. | Retención Prom. | Hook (~5%) | Mitad (~50%) | Final (~95%) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in rows:
        like_pct = f"{(r['likes'] / r['views'] * 100):.1f}%" if r["views"] else "0.0%"
        ret_avg = f"{r['avg_pct']:.1f}% ({r['avg_dur']:.0f}s)" if r.get("avg_pct") is not None else "—"
        hook = f"{r['hook_5pct']:.1f}%" if r.get("hook_5pct") is not None else "—"
        mid = f"{r['mid_50pct']:.1f}%" if r.get("mid_50pct") is not None else "—"
        end = f"{r['end_95pct']:.1f}%" if r.get("end_95pct") is not None else "—"
        lines.append(
            f"| {r['title']} | `{r['id']}` | `{r['dur']}` | {r['views']:,} | {r['likes']} | {like_pct} | {r['comments']} | {ret_avg} | {hook} | {mid} | {end} |"
        )

    preserved_marker = "## Notas y TikTok Studio"
    if existing_text and preserved_marker in existing_text:
        idx = existing_text.index(preserved_marker)
        lines += ["", existing_text[idx:].rstrip()]
    else:
        lines += [
            "",
            preserved_marker,
            "",
            "- *(Pega aquí capturas o datos de retención de TikTok Studio a las 24–48 h de cada subida para cruzar aprendizajes con YouTube.)*",
        ]
    return "\n".join(lines) + "\n"


def cmd_analytics(args: argparse.Namespace) -> int:
    """Inspect recent YouTube channel metrics and retention analytics."""
    creds = get_credentials(
        client_secret_path=Path(args.client_secret) if args.client_secret else None,
        token_path=Path(args.token),
        interactive=not args.no_interactive,
        require_all_scopes=True,
    )
    youtube = build_youtube_client(creds)
    channel, videos = _fetch_recent_videos(youtube, args.limit)
    if not channel:
        print("No se encontró un canal de YouTube en la cuenta autenticada.")
        return 1

    print_channel_info(channel)
    end_d = date.today()
    start_d = end_d - timedelta(days=max(1, args.days))
    start_s, end_s = start_d.isoformat(), end_d.isoformat()

    has_analytics = creds.has_scopes([ANALYTICS_SCOPE])
    analytics_note: str | None = None
    ana_by_vid: dict[str, dict[str, float]] = {}
    ret_by_vid: dict[str, dict[str, float]] = {}

    if not has_analytics:
        analytics_note = (
            "El token actual no tiene el permiso 'yt-analytics.readonly'. "
            "Ejecuta 'python youtube_manager.py auth --reset' "
            "para autorizar curvas de retención (asegúrate de tener habilitada 'YouTube Analytics API' en Google Cloud Console)."
        )
        print(f"AVISO: {analytics_note}\n")
    else:
        analytics = build_analytics_client(creds)
        ana_by_vid, analytics_note = _query_analytics_videos(analytics, start_s, end_s, args.limit)
        if analytics_note:
            print(f"AVISO: {analytics_note}\n")
        else:
            target_ids = [args.video_id] if args.video_id else [v["id"] for v in videos[:5]]
            for vid in target_ids:
                curve = _query_retention_milestones(analytics, vid, start_s, end_s)
                if curve:
                    ret_by_vid[vid] = curve

    rows: list[dict[str, Any]] = []
    for v in videos:
        vid = v["id"]
        sn = v.get("snippet", {})
        st = v.get("statistics", {})
        cd = v.get("contentDetails", {})
        ana = ana_by_vid.get(vid, {})
        curve = ret_by_vid.get(vid, {})
        row = {
            "id": vid,
            "title": sn.get("title", ""),
            "published": sn.get("publishedAt", "")[:10],
            "privacy": v.get("status", {}).get("privacyStatus", "?"),
            "dur": _format_iso_duration(cd.get("duration", "")),
            "views": int(st.get("viewCount", 0) or 0),
            "likes": int(st.get("likeCount", 0) or 0),
            "comments": int(st.get("commentCount", 0) or 0),
            "avg_pct": ana.get("averageViewPercentage"),
            "avg_dur": ana.get("averageViewDuration"),
            "hook_5pct": curve.get("hook_5pct"),
            "mid_50pct": curve.get("mid_50pct"),
            "end_95pct": curve.get("end_95pct"),
        }
        rows.append(row)
        ret_str = ""
        if row["avg_pct"] is not None:
            ret_str = f" | ret={row['avg_pct']:.1f}% ({row['avg_dur']:.0f}s)"
        if row["hook_5pct"] is not None:
            ret_str += f" | curva 5%/50%/95%={row['hook_5pct']}%/{row['mid_50pct']}%/{row['end_95pct']}%"
        print(
            f"- [{row['privacy']}] {row['title']} ({row['id']}, {row['dur']}) | "
            f"views={row['views']} | likes={row['likes']} | comments={row['comments']}{ret_str}"
        )

    if args.save:
        out_path = Path(args.save)
        existing = out_path.read_text(encoding="utf-8") if out_path.is_file() else None
        md = _format_analytics_markdown(channel, rows, has_analytics and not analytics_note, analytics_note, start_s, end_s, existing)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(md, encoding="utf-8")
        print(f"\nReporte guardado en: {out_path}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(description="Gestor de subidas a YouTube via API v3")
    parser.add_argument("--client-secret", help="Ruta al archivo client_secret.json")
    parser.add_argument(
        "--token",
        default=str(DEFAULT_TOKEN_PATH),
        help=f"Ruta al token OAuth (por defecto: {DEFAULT_TOKEN_PATH})",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    auth_p = subparsers.add_parser("auth", help="Autenticar o cambiar de canal de YouTube")
    auth_p.add_argument(
        "--reset",
        action="store_true",
        help="Elimina el token anterior para vincular otro canal",
    )
    auth_p.set_defaults(func=cmd_auth)

    status_p = subparsers.add_parser("status", help="Ver el canal conectado actualmente")
    status_p.set_defaults(func=cmd_status)

    up_p = subparsers.add_parser("upload", help="Subir un video al canal conectado")
    up_p.add_argument("--video", required=True, help="Ruta al archivo .mp4")
    up_p.add_argument("--title", help="Título del video (máx. 100 caracteres)")
    up_p.add_argument("--description", default="", help="Descripción del video")
    up_p.add_argument("--description-file", help="Archivo de texto con la descripción")
    up_p.add_argument("--tags", help="Etiquetas separadas por comas")
    up_p.add_argument("--category", default="28", help="ID de categoría (28 = Ciencia y Tecnología)")
    up_p.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default="private",
        help="Privacidad del video (por defecto: private)",
    )
    up_p.add_argument("--publish-at", help="Fecha ISO 8601 UTC para programar (ej. 2026-12-13T18:00:00Z)")
    up_p.add_argument("--thumbnail", help="Ruta a la imagen de miniatura (.jpg o .png)")
    up_p.add_argument("--made-for-kids", action="store_true", help="Marcar como contenido para niños")
    up_p.set_defaults(func=cmd_upload)

    priv_p = subparsers.add_parser("set-privacy", help="Cambiar la privacidad de un video existente")
    priv_p.add_argument("--video-id", required=True, help="ID del video en YouTube")
    priv_p.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        required=True,
        help="Nueva privacidad del video",
    )
    priv_p.set_defaults(func=cmd_set_privacy)

    com_p = subparsers.add_parser("comment", help="Publicar un comentario en un video público")
    com_p.add_argument("--video-id", required=True, help="ID del video en YouTube")
    com_p.add_argument("--text", default="", help="Texto del comentario")
    com_p.add_argument("--text-file", help="Archivo de texto con el comentario")
    com_p.add_argument(
        "--no-interactive",
        action="store_true",
        help="No abrir el navegador si falta el permiso youtube.force-ssl",
    )
    com_p.set_defaults(func=cmd_comment)

    ana_p = subparsers.add_parser("analytics", help="Consultar métricas y retención del canal")
    ana_p.add_argument("--days", type=int, default=28, help="Ventana de días hacia atrás (por defecto: 28)")
    ana_p.add_argument("--limit", type=int, default=15, help="Máximo de videos recientes a consultar")
    ana_p.add_argument("--video-id", help="Consultar curva de retención de un video concreto")
    ana_p.add_argument(
        "--no-interactive",
        action="store_true",
        help="No abrir el navegador si faltan permisos de Analytics (solo lectura Data API)",
    )
    ana_p.add_argument("--save", help="Ruta Markdown donde guardar/actualizar el reporte")
    ana_p.set_defaults(func=cmd_analytics)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except HttpError as err:
        details = err.content.decode("utf-8", errors="replace") if err.content else str(err)
        try:
            parsed = json.loads(details)
            details = json.dumps(parsed, indent=2, ensure_ascii=False)
        except Exception:
            pass
        print(f"Error de la API de YouTube:\n{details}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
