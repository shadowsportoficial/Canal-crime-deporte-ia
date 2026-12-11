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
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.8},
    }
    resp = requests.post(url, json=payload, timeout=90)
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


def construir_prompt(reglas_nicho: str) -> str:
    return (
        f"{reglas_nicho}\n\n"
        "Genera hoy 3 ideas de videos y desarrolla el guion completo de la mejor idea.\n"
        "Sigue exactamente el formato y las reglas indicadas arriba."
    )


def guardar_archivos(salida_texto: str) -> None:
    fecha = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M")
    carpeta_ideas = Path("ideas")
    carpeta_guiones = Path("guiones/pendientes")
    carpeta_ideas.mkdir(parents=True, exist_ok=True)
    carpeta_guiones.mkdir(parents=True, exist_ok=True)

    archivo_lote = carpeta_ideas / f"lote_{fecha}.md"
    archivo_lote.write_text(salida_texto, encoding="utf-8")

    archivo_guion = carpeta_guiones / f"guion_{fecha}.md"
    archivo_guion.write_text(salida_texto, encoding="utf-8")


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Falta la variable de entorno GEMINI_API_KEY.")

    reglas_nicho = cargar_nicho()
    prompt = construir_prompt(reglas_nicho)
    salida = pedir_ia(prompt, api_key)
    guardar_archivos(salida)
    print("Contenido generado y guardado correctamente.")


if __name__ == "__main__":
    main()
