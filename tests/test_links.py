"""
Офлайн-тесты links.py: нормализация ссылок, ссылка «в диалог», HTML, мессенджеры.

Запуск (из папки бота):
  $env:PYTHONPATH="D:\\Репетиторство DSH\\bot\\pkgs"
  .\\python\\python.exe -m pytest tests\\test_links.py -q

Никакой сети и никаких запросов к Google Sheets — только чистые функции.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

import links


# --------------------------------------------------------------------------- #
# normalize_link: удаление ссылки
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw", ["", "   ", "-", "—", "нет", "убрать",
                                 "  нет  ", "УБРАТЬ"])
def test_normalize_remove(raw):
    """Пусто и слова-отказы означают «убрать ссылку»."""
    assert links.normalize_link(raw) == ""


# --------------------------------------------------------------------------- #
# normalize_link: схема «://» — отдаём как есть
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw", [
    "https://t.me/ivan",
    "http://vk.com/ivan",
    "tg://resolve?domain=ivan",
    "viber://chat?number=%2B79991234567",
    "whatsapp://send?phone=79991234567",
    "max://user/123",
    "mailto:ivan@example.com",
])
def test_normalize_scheme_passthrough(raw):
    assert links.normalize_link(raw) == raw


def test_normalize_scheme_keeps_spaces_inside():
    """Внутри строки со схемой ничего не чистим."""
    raw = "https://t.me/ivan?text=привет мир"
    assert links.normalize_link(raw) == raw


@pytest.mark.parametrize("raw", [
    "id:1234567890", "ID 1234567890", "TG://USER?ID=1234567890",
])
def test_telegram_id_is_a_clickable_account_link(raw):
    url = "tg://user?id=1234567890"
    assert links.normalize_link(raw) == url
    assert links.dialog_link(url) == url
    assert links.detect_messenger(url) == "Telegram"
    assert links.link_html(url, "<Ученик>") == f'<a href="{url}">&lt;Ученик&gt;</a>'


@pytest.mark.parametrize("raw", [
    "id:0", "id:-1001234567890", "id:abc", "id:1099511627776",
    "tg://user?id=123abc", "tg://user?id=123&foo=bar",
])
def test_invalid_telegram_id_cannot_be_saved_as_a_link(raw):
    assert links.normalize_link(raw) is None
    assert links.link_html(raw, "Ученик") == "Ученик"


# --------------------------------------------------------------------------- #
# normalize_link: @username
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw,expected", [
    ("@ivan", "https://t.me/ivan"),
    ("  @ivan  ", "https://t.me/ivan"),
    ("@ivan petrov", "https://t.me/ivanpetrov"),
    ("@ ivan", "https://t.me/ivan"),
    ("@Ivan_Petrov", "https://t.me/Ivan_Petrov"),
])
def test_normalize_at_username(raw, expected):
    assert links.normalize_link(raw) == expected


@pytest.mark.parametrize("raw", ["@", "@   "])
def test_normalize_at_empty_is_none(raw):
    """«@» без имени — не распознано (не пустая строка!)."""
    assert links.normalize_link(raw) is None


# --------------------------------------------------------------------------- #
# normalize_link: домен без схемы
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw,expected", [
    ("vk.com/ivan", "https://vk.com/ivan"),
    ("wa.me/79991234567", "https://wa.me/79991234567"),
    ("t.me/x", "https://t.me/x"),
    ("telegram.me/x", "https://telegram.me/x"),
    ("max.ru/x", "https://max.ru/x"),
    ("viber.com/x", "https://viber.com/x"),
    ("whatsapp.com/send?phone=79991234567",
     "https://whatsapp.com/send?phone=79991234567"),
    ("VK.COM/Ivan", "https://VK.COM/Ivan"),
])
def test_normalize_bare_domain(raw, expected):
    assert links.normalize_link(raw) == expected


def test_normalize_domain_is_case_insensitive_but_untouched():
    """Регистр пользователя не меняем, только добавляем схему."""
    assert links.normalize_link("Wa.Me/79991234567") == "https://Wa.Me/79991234567"


@pytest.mark.parametrize("raw", [
    "ivan.com two",          # пробел — уже не домен
    ".com/x",                # начинается с точки
    "ivan.",                 # TLD пустой
    "ivan.c",                # TLD из одной буквы
    "ivan.t!xt",             # TLD не буквенно-цифровой
])
def test_normalize_looks_like_domain_negative(raw):
    """Похоже на домен, но не домен — уходит в другие ветки / None."""
    assert links.normalize_link(raw) is None


def test_normalize_cyrillic_domain():
    """Кириллический домен — всё ещё домен."""
    assert links.normalize_link("иван.рф") == "https://иван.рф"


def test_normalize_email_is_not_a_link():
    """E-mail — не мессенджер-ссылка."""
    assert links.normalize_link("ivan@example.com") is None


# --------------------------------------------------------------------------- #
# normalize_link: телефоны
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw,expected", [
    ("+79991234567", "https://t.me/+79991234567"),
    ("79991234567", "https://t.me/+79991234567"),
    ("89991234567", "https://t.me/+79991234567"),
    ("+7 999 123-45-67", "https://t.me/+79991234567"),
    ("8 (999) 123-45-67", "https://t.me/+79991234567"),
    ("8-999-123-45-67", "https://t.me/+79991234567"),
    ("+7(999)1234567", "https://t.me/+79991234567"),
    ("9991234567", "https://t.me/+9991234567"),
    ("+1 202 555 0147", "https://t.me/+12025550147"),
    ("+799912345678", "https://t.me/+799912345678"),      # 12 цифр
    ("+7999123456789", "https://t.me/+7999123456789"),    # 13 цифр
    ("8999123456", "https://t.me/+8999123456"),           # 8, но не 11 цифр
])
def test_normalize_phone(raw, expected):
    assert links.normalize_link(raw) == expected


def test_normalize_phone_8_only_for_11_digits():
    """«8» в начале меняется на +7 только при 11 цифрах."""
    assert links.normalize_link("812345678") is None      # 9 цифр — мало
    assert links.normalize_link("8812345678901") == "https://t.me/+8812345678901"


@pytest.mark.parametrize("raw", [
    "12345",              # 5 цифр — мало
    "999123456",          # 9 цифр — мало
    "12345678901234",     # 14 цифр — много
])
def test_normalize_phone_bad_length(raw):
    assert links.normalize_link(raw) is None


@pytest.mark.parametrize("raw", [
    "позвонить 89991234567",   # буквы рядом с цифрами
    "999-123-45-67 доб. 5",    # посторонний текст
])
def test_normalize_phone_with_letters_is_none(raw):
    assert links.normalize_link(raw) is None


# --------------------------------------------------------------------------- #
# normalize_link: не распознано
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw", [
    "привет",
    "позвони мне",
    "#$%^",
    "###",
])
def test_normalize_unrecognized(raw):
    assert links.normalize_link(raw) is None


def test_normalize_none_input():
    assert links.normalize_link(None) == ""


# --------------------------------------------------------------------------- #
# dialog_link
# --------------------------------------------------------------------------- #
def test_dialog_link_empty():
    assert links.dialog_link("") == ""
    assert links.dialog_link("   ") == ""
    assert links.dialog_link(None) == ""


@pytest.mark.parametrize("url,expected", [
    ("https://vk.com/ivan", "https://vk.me/ivan"),
    ("https://vk.com/id123", "https://vk.me/id123"),
    ("http://vk.com/ivan", "https://vk.me/ivan"),
    ("https://www.vk.com/ivan", "https://vk.me/ivan"),
    ("https://m.vk.com/ivan", "https://vk.me/ivan"),
    ("vk.com/ivan", "https://vk.me/ivan"),
    ("https://vk.com/ivan/", "https://vk.me/ivan"),
])
def test_dialog_link_vk(url, expected):
    assert links.dialog_link(url) == expected


@pytest.mark.parametrize("url", [
    "https://vk.com/",
    "https://vk.me/ivan",
    "https://vk.com/wall-1_2",
])
def test_dialog_link_vk_untouched(url):
    """Сложные/уже диалоговые ВК-ссылки не трогаем."""
    assert links.dialog_link(url) == url


def test_dialog_link_vk_keeps_query_and_fragment():
    """Параметры ВК значимы — при переносе на vk.me их не теряем."""
    assert links.dialog_link("https://vk.com/ivan?w=wall-1_2") == \
        "https://vk.me/ivan?w=wall-1_2"
    assert links.dialog_link("https://vk.com/ivan#top") == "https://vk.me/ivan#top"


@pytest.mark.parametrize("url", [
    "https://wa.me/79991234567",
    "wa.me/79991234567",
])
def test_dialog_link_whatsapp_ok(url):
    assert links.dialog_link(url) == url


@pytest.mark.parametrize("url,expected", [
    ("https://whatsapp.com/send?phone=79991234567",
     "https://wa.me/79991234567"),
    ("https://www.whatsapp.com/send?phone=79991234567",
     "https://wa.me/79991234567"),
    ("https://whatsapp.com/send?phone=%2B79991234567",
     "https://wa.me/79991234567"),
    ("https://api.whatsapp.com/send?phone=79991234567",
     "https://wa.me/79991234567"),
    ("https://whatsapp.com/79991234567", "https://wa.me/79991234567"),
])
def test_dialog_link_whatsapp_converted(url, expected):
    assert links.dialog_link(url) == expected


@pytest.mark.parametrize("url", [
    "https://whatsapp.com/",
    "https://whatsapp.com/download",
    "https://whatsapp.com/send?phone=123",       # номер слишком короткий
])
def test_dialog_link_whatsapp_no_number_untouched(url):
    assert links.dialog_link(url) == url


@pytest.mark.parametrize("url", [
    "https://t.me/ivan",
    "https://t.me/+79991234567",
    "tg://resolve?domain=ivan",
    "viber://chat?number=%2B79991234567",
    "https://viber.com/ivan",
    "https://max.ru/x",
    "https://example.com/x",
    "просто текст",
])
def test_dialog_link_others_untouched(url):
    assert links.dialog_link(url) == url


# --------------------------------------------------------------------------- #
# link_html
# --------------------------------------------------------------------------- #
def test_link_html_https():
    assert links.link_html("https://t.me/ivan", "Иван") == \
        '<a href="https://t.me/ivan">Иван</a>'


def test_link_html_http():
    assert links.link_html("http://example.com", "сайт") == \
        '<a href="http://example.com">сайт</a>'


def test_link_html_escapes_url_quotes():
    out = links.link_html('https://example.com/?a=1&b="2"', "x")
    assert out == '<a href="https://example.com/?a=1&amp;b=&quot;2&quot;">x</a>'


def test_link_html_escapes_label():
    out = links.link_html("https://t.me/ivan", "<Иван & К°>")
    assert out == '<a href="https://t.me/ivan">&lt;Иван &amp; К°&gt;</a>'


def test_link_html_escapes_url_ampersand():
    assert links.link_html("https://a.com/?x=1&y=2", "L") == \
        '<a href="https://a.com/?x=1&amp;y=2">L</a>'


@pytest.mark.parametrize("url", [
    "tg://resolve?domain=ivan",
    "viber://chat?number=123",
    "+79991234567",
    "просто текст",
    "",
])
def test_link_html_non_http_is_plain_text(url):
    assert links.link_html(url, "Иван") == "Иван"


def test_link_html_plain_text_escaped():
    assert links.link_html("tg://x", "<b>Иван</b>") == "&lt;b&gt;Иван&lt;/b&gt;"


@pytest.mark.parametrize("label", ["", None])
def test_link_html_empty_label(label):
    """Пустая подпись — показывать нечего."""
    assert links.link_html("https://t.me/ivan", label) == ""


def test_link_html_label_whitespace_kept():
    assert links.link_html("https://t.me/ivan", " ") == \
        '<a href="https://t.me/ivan"> </a>'


# --------------------------------------------------------------------------- #
# MESSENGERS / detect_messenger
# --------------------------------------------------------------------------- #
def test_messengers_structure():
    assert isinstance(links.MESSENGERS, list)
    assert len(links.MESSENGERS) == 5
    names = [m["name"] for m in links.MESSENGERS]
    assert names == ["Telegram", "WhatsApp", "ВКонтакте", "Viber", "Max"]
    for m in links.MESSENGERS:
        assert set(m) == {"name", "домены"}
        assert m["домены"] and all(isinstance(d, str) and d for d in m["домены"])


def test_messengers_domains_exact():
    expected = {
        "Telegram": ["t.me", "telegram.me"],
        "WhatsApp": ["wa.me", "whatsapp.com"],
        "ВКонтакте": ["vk.com", "vk.me"],
        "Viber": ["viber.com", "viber://"],
        "Max": ["max.ru"],
    }
    assert {m["name"]: m["домены"] for m in links.MESSENGERS} == expected


@pytest.mark.parametrize("url,expected", [
    ("https://t.me/ivan", "Telegram"),
    ("https://telegram.me/ivan", "Telegram"),
    ("tg://resolve?domain=ivan", "Telegram"),
    ("@ivan", "Telegram"),
    ("https://t.me/+79991234567", "Telegram"),
    ("https://wa.me/79991234567", "WhatsApp"),
    ("https://whatsapp.com/send?phone=7999", "WhatsApp"),
    ("whatsapp://send?phone=7999", "WhatsApp"),
    ("https://vk.com/ivan", "ВКонтакте"),
    ("https://vk.me/ivan", "ВКонтакте"),
    ("viber://chat?number=123", "Viber"),
    ("https://viber.com/ivan", "Viber"),
    ("https://max.ru/x", "Max"),
    ("max://user/1", "Max"),
])
def test_detect_messenger(url, expected):
    assert links.detect_messenger(url) == expected


@pytest.mark.parametrize("url", [
    "https://example.com/ivan",
    "просто текст",
    "",
    None,
    "   ",
    "https://odnoklassniki.ru/x",
])
def test_detect_messenger_other(url):
    assert links.detect_messenger(url) == "Другое"


def test_detect_messenger_case_insensitive():
    assert links.detect_messenger("HTTPS://T.ME/IVAN") == "Telegram"


def test_detect_messenger_subdomain():
    assert links.detect_messenger("https://api.whatsapp.com/x") == "WhatsApp"
    assert links.detect_messenger("https://m.vk.com/ivan") == "ВКонтакте"
    assert links.detect_messenger("https://web.telegram.me/x") == "Telegram"


def test_detect_messenger_domain_outside_host_is_other():
    """Домен в пути/запросе — не мессенджер (иначе ложные срабатывания)."""
    assert links.detect_messenger("https://example.com/vk.com/ivan") == "Другое"
    assert links.detect_messenger("https://example.com/?next=t.me") == "Другое"
    assert links.detect_messenger("напиши мне в vk.com/ivan") == "Другое"


def test_detect_messenger_own_scheme():
    assert links.detect_messenger("tg://resolve?domain=ivan") == "Telegram"
    assert links.detect_messenger("max://user/1") == "Max"
    assert links.detect_messenger("whatsapp://send?phone=7999") == "WhatsApp"
    assert links.detect_messenger("viber://chat?number=123") == "Viber"
    assert links.detect_messenger("ftp://example.com") == "Другое"


# --------------------------------------------------------------------------- #
# Связка функций: ввод репетитора -> ссылка -> диалог -> HTML
# --------------------------------------------------------------------------- #
def test_chain_from_user_input_to_dialog_html():
    url = links.normalize_link("vk.com/ivan")
    assert url == "https://vk.com/ivan"
    assert links.detect_messenger(url) == "ВКонтакте"
    dialog = links.dialog_link(url)
    assert dialog == "https://vk.me/ivan"
    assert links.link_html(url, "Иван") == '<a href="https://vk.com/ivan">Иван</a>'
