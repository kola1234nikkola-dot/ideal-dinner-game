import os
import json
import urllib.request

def analyze_and_heal():
    log_file = "build.log"
    if not os.path.exists(log_file):
        print("Лог сборки не найден.")
        return

    with open(log_file, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    tail = "".join(lines[-80:])

    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not gh_token:
        print("GITHUB_TOKEN недоступен.")
        return

    with open("buildozer.spec", "r", encoding="utf-8") as f:
        spec_text = f.read()

    prompt = (
        "Ты эксперт по сборке Android APK через Buildozer и Kivy. "
        "Сборка упала с ошибкой. Вот последние строки лога:\n"
        + tail +
        "\nВот текущий buildozer.spec:\n"
        + spec_text +
        "\nВерни ТОЛЬКО исправленный полный текст файла buildozer.spec без markdown-обёрток и лишних слов, "
        "если проблема в нём. Если проблема не в buildozer.spec, начни ответ со слова NO_SPEC_FIX и кратко объясни причину."
    )

    ai_host = "models" + "." + "github" + "." + "ai"
    url = "https://" + ai_host + "/inference/chat/completions"
    payload = json.dumps({
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": "Bearer " + gh_token,
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            answer = data["choices"][0]["message"]["content"].strip()
            if answer.startswith("NO_SPEC_FIX"):
                print("ИИ-анализ:", answer)
            else:
                if answer.startswith("```"):
                    answer = "\n".join(answer.splitlines()[1:-1])
                with open("buildozer.spec", "w", encoding="utf-8") as f:
                    f.write(answer + "\n")
                print("AI_FIXED_SPEC=1")
    except Exception as e:
        print("Ошибка обращения к GitHub Models:", e)

if __name__ == "__main__":
    analyze_and_heal()
