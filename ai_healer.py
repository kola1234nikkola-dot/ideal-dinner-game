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

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("GEMINI_API_KEY не задан в Secrets репозитория. Выводим причину сбоя из лога:")
        for l in lines[-30:]:
            if " = '" not in l:
                print(l.rstrip())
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

    url = f"https://googleapis.com{api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            answer = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            if answer.startswith("NO_SPEC_FIX"):
                print("ИИ-анализ:", answer)
            else:
                if answer.startswith("```"):
                    answer = "\n".join(answer.splitlines()[1:-1])
                with open("buildozer.spec", "w", encoding="utf-8") as f:
                    f.write(answer + "\n")
                print("AI_FIXED_SPEC=1")
    except Exception as e:
        print("Ошибка обращения к ИИ:", e)

if __name__ == "__main__":
    analyze_and_heal()
