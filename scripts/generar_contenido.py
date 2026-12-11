import datetime
import os
from pathlib import Path
import requests


def cargar_nicho() -> str:
    ruta = Path("config/nicho.md")
    if not ruta.exists():
        raise FileNotFoundError("No se encontró config/nicho.md")
    return ruta.read_text(encoding="utf-8")


def _llamar_modelo(modelo: str, prompt: str, api_key: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{modelo}:generateContent?key={api_key}"
    )
    payload = {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "Eres Expediente Noir, guionista e investigador en español para Shadow Sport TV, "
                        "un canal de true crime deportivo con estética misteriosa y sobria estilo noir. "
                        "Responde SIEMPRE en español natural. Nunca escribas borradores, "
                        "razonamiento interno ni texto en inglés."
                    )
                }
            ]
        },
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65},
    }
    resp = requests.post(url, json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def pedir_ia(prompt: str, api_key: str) -> str:
    modelos_candidatos = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
    ]
    ultimo_error = None

    for modelo in modelos_candidatos:
        try:
            return _llamar_modelo(modelo, prompt, api_key)
        except requests.exceptions.HTTPError as err:
            status = err.response.status_code if err.response is not None else None
            if status in (400, 404):
                ultimo_error = err
                continue
            raise

    list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    list_resp = requests.get(list_url, timeout=30)
    list_resp.raise_for_status()

    for m in list_resp.json().get("models", []):
        metodos = m.get("supportedGenerationMethods", [])
        if "generateContent" not in metodos:
            continue
        nombre_modelo = m["name"].split("/")[-1]
        if any(tag in nombre_modelo.lower() for tag in ("tts", "audio", "image", "embedding")):
            continue
        try:
            return _llamar_modelo(nombre_modelo, prompt, api_key)
        except requests.exceptions.HTTPError as err:
            status = err.response.status_code if err.response is not None else None
            if status in (400, 404):
                ultimo_error = err
                continue
            raise

    if ultimo_error:
        raise ultimo_error
    raise RuntimeError("No se encontró ningún modelo de texto disponible para esta API key.")


def limpiar_salida(texto: str) -> str:
    marcador = "### Expediente del Caso"
    indice = texto.find(marcador)
    if indice != -1:
        return texto[indice:].strip()
    return texto.strip()


def construir_prompt(reglas_nicho: str, tema: str) -> str:
    if tema.strip():
        instruccion_extra = (
            f"\nCASO OBLIGATORIO PARA HOY EN SHADOW SPORT TV: {tema.strip()}\n"
            "Todo el paquete (video principal de YouTube y al menos 3 clips) debe tratar este caso.\n"
        )
    else:
        instruccion_extra = (
            "\nElige un caso real de true crime deportivo, misterio, escándalo o fraude "
            "con atmósfera noir para Shadow Sport TV.\n"
        )

    return (
        f"{reglas_nicho}\n"
        f"{instruccion_extra}\n"
        "REGLAS ESTRICTAS DE FORMATO Y CONTENIDO:\n"
        "- Todo en español natural, misterioso y directo. Cero inglés.\n"
        "- No escribas borradores, razonamiento previo ni notas fuera de la estructura.\n"
        "- Empieza exactamente con '### Expediente del Caso'.\n"
        "- Incluye primero la sección '## Video Principal — YouTube (Ciclo Quincenal)' con:\n"
        "  TITULO_YT:\n"
        "  GANCHO_YT:\n"
        "  GUION_VOZ_YT:\n"
        "  DIRECCION_VISUAL_NOIR_YT:\n"
        "- Luego incluye la sección '## Clips para TikTok y Shorts (Mínimo 3 Clips)' con al menos 3 clips "
        "numerados (Clip 1, Clip 2, Clip 3), y en cada clip usa:\n"
        "  TITULO_CLIP:\n"
        "  PLATAFORMA:\n"
        "  GANCHO_CLIP:\n"
        "  GUION_VOZ_CLIP:\n"
        "  DIRECCION_VISUAL_NOIR_CLIP:\n"
    )


def guardar_archivos(salida_texto: str) -> None:
    fecha = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M")
    carpeta_expedientes = Path("expedientes")
    carpeta_guiones = Path("guiones/pendientes")
    carpeta_expedientes.mkdir(parents=True, exist_ok=True)
    carpeta_guiones.mkdir(parents=True, exist_ok=True)

    (carpeta_expedientes / f"expediente_{fecha}.md").write_text(salida_texto, encoding="utf-8")
    (carpeta_guiones / f"paquete_{fecha}.md").write_text(salida_texto, encoding="utf-8")


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Falta la variable de entorno GEMINI_API_KEY.")

    reglas_nicho = cargar_nicho()
    tema_custom = os.environ.get("INPUT_TEMA_CUSTOM", "").strip()
    prompt = construir_prompt(reglas_nicho, tema_custom)
    salida_bruta = pedir_ia(prompt, api_key)
    salida_limpia = limpiar_salida(salida_bruta)
    guardar_archivos(salida_limpia)
    print("Expediente Noir de Shadow Sport TV generado y guardado correctamente.")


if __name__ == "__main__":
    main()
