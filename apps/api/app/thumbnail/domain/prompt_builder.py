"""Constrói o prompt de imagem para geração de thumbnail (estilo viral, sem texto na imagem)."""

from app.thumbnail.domain.thumbnail_i18n import ThumbnailLang

_NO_TEXT_RULE = "The image must contain ZERO text: no words, no letters, no labels."
_NO_TEXT_RULE_PT = "A imagem não deve conter texto: sem palavras, letras ou rótulos."
_NO_TEXT_RULE_ES = "La imagen no debe contener texto: sin palabras, letras ni etiquetas."
_NO_TEXT_RULE_FR = "L'image ne doit contenir AUCUN texte : pas de mots, pas de lettres, pas d'étiquettes."


def build_prompt(visual_hook: str, lang: ThumbnailLang = "en") -> str:
    """
    Gera o prompt de imagem para a IA a partir do visual hook.
    O gancho central segue o idioma do canal; instruções técnicas permanecem claras para o modelo.
    """
    default_central = {
        "en": "Central visual based on the video topic.",
        "pt": "Elemento visual central alinhado ao tema do vídeo.",
        "es": "Elemento visual central acorde al tema del video.",
        "fr": "Élément visuel central aligné avec le sujet de la vidéo.",
    }
    central = (visual_hook or "").strip() or default_central.get(lang, default_central["en"])
    if lang == "pt":
        return (
            "Miniatura para YouTube, cinematográfica, alto contraste, cores vibrantes.\n"
            f"Elemento central: {central}.\n"
            "Profundidade de campo, luz de contorno dramática, reflexos.\n"
            "Fundo: ambiente escuro cinematográfico com bokeh.\n"
            "Alto contraste, estilo viral de miniatura.\n"
            f"{_NO_TEXT_RULE_PT}\n"
            "Resolução 8k."
        ).strip()
    if lang == "es":
        return (
            "Miniatura de YouTube cinematográfica, alto contraste, colores vibrantes.\n"
            f"Elemento central: {central}.\n"
            "Profundidad de campo, luz lateral dramática, reflejos.\n"
            "Fondo: entorno oscuro cinematográfico con bokeh.\n"
            "Alto contraste, estilo viral de miniatura.\n"
            f"{_NO_TEXT_RULE_ES}\n"
            "Resolución 8k."
        ).strip()
    if lang == "fr":
        return (
            "Miniature YouTube cinématographique, contraste élevé, couleurs vibrantes.\n"
            f"Élément central : {central}.\n"
            "Profondeur de champ, éclairage de contour dramatique, reflets.\n"
            "Fond : environnement sombre cinématographique avec bokeh.\n"
            "Contraste élevé, style viral de miniature YouTube.\n"
            f"{_NO_TEXT_RULE_FR}\n"
            "Résolution 8k."
        ).strip()
    return (
        "Cinematic YouTube thumbnail, high contrast, vibrant colors.\n"
        f"Central Visual: {central}.\n"
        "Depth of field, dramatic rim lighting, glowing highlights.\n"
        "Background: dark cinematic environment with bokeh particles.\n"
        "High contrast, viral YouTube thumbnail style.\n"
        f"{_NO_TEXT_RULE}\n"
        "8k resolution."
    ).strip()
