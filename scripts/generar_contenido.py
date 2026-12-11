import datetime
import json
import os
from pathlib import Path
import requests


def cargar_nicho() -> str:
    ruta = Path("config/nicho.md")
    if not ruta.exists():
        raise FileNotFoundError("No se encontró config/nicho.md")
    return ruta.read_text(encoding="utf-8")


def pedir_ia(prompt: str, api_key: str) -> str:
    modelos_candidatos = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
    ]
    ultimo_error = None

    for modelo in modelos_candidatos:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{modelo}:generateContent?key={api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8},
        }
        resp = requests.post(url, json=payload, timeout=90)
        if resp.status_code == 404:
            ultimo_error = requests.exceptions.HTTPError(
                f"404 para el modelo {modelo}", response=resp
            )
            continue
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    list_resp = requests.get(list_url, timeout=30)
    list_resp.raise_for_status()
    for m in list_resp.json().get("models", []):
        metodos = m.get("supportedGenerationMethods", [])
        if "generateContent" in metodos:
            nombre_modelo = m["name"].split("/")[-1]
            gen_url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{nombre_modelo}:generateContent?key={api_key}"
            )
            gen_resp = requests.post(
                gen_url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.8},
                },
                timeout=90,
            )
            if gen_resp.status_code != 404:
                gen_resp.raise_for_status()
                gen_data = gen_resp.json()
                return gen_data["candidates"][0]["content"]["parts"][0]["text"]

    if ultimo_error:
        raise ultimo_error
    raise RuntimeError("No se encontró ningún modelo disponible con generateContent para esta API key.")

def guardar_archivos(salida_texto: str) -> None:
    fecha = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M")
    carpeta_ideas = Path("ideas")
    carpeta_guiones = Path("guiones/pendientes")
    carpeta_ideas.mkdir(parents=True, exist_ok=True)
    carpeta_guiones.mkdir(parents=True, exist_ok=True)

    # Guarda el lote completo de ideas y guiones del día
    archivo_lote = carpeta_ideas / f"lote_{fecha}.md"
    archivo_lote.write_text(salida_texto, encoding="utf-8")

    # Crea también un archivo individual listo para producción local
    archivo_guion = carpeta_guiones / f"guion_{fecha}.md"
    archivo_guion.write_text(salida_texto, encoding="utf-8")


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Falta la variable de entorno GEMINI_API_KEY")

    nicho = cargar_nicho()

    prompt = f"""
Eres un productor y guionista especializado en el siguiente nicho:
{nicho}

Genera hoy:
1. 3 ideas breves para TikTok y 2 ideas para YouTube (casos reales de true crime deportivo, estafas, fraudes o conspiraciones/teorías del deporte).
2. Un guion completo listo para narrar en voz en off para TikTok y otro para YouTube, siguiendo exactamente las reglas de config/nicho.md.

Escribe el resultado en español claro, directo y bien formateado en Markdown.
"""

    respuesta = pedir_ia(prompt, api_key)
    guardar_archivos(respuesta)
    print("Contenido generado y guardado correctamente.")


if __name__ == "__main__":
    main()
