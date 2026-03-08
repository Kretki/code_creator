from playwright.sync_api import sync_playwright
from playwright_stealth import stealth_sync
import time
import json
import hashlib

def save_running_data(json_file, key, value):
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    data[key] = value
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f)

def parse_md(md_file, key):
    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if '###' not in line:
            continue
        if key in line:
            return lines[i + 1]

class WebsiteBasicConnector():
    """
    Класс основного подключения к сервису и взаимодействия с сервисом
    """
    def __init__(self, env_file='ENV.json'):
        """
        Инициализация основных параметров из файла ENV
        """
        with open(env_file, "r", encoding="utf-8") as f:
            env_data = json.load(f) 
        self.__website_link           = env_data['website_link']
        self.__subpage_link           = self.__website_link + env_data['sub_project_link']
        self.__cookies_file           = env_data['cookies_file']
        self.__div_empty_xpath        = env_data['div_empty_xpath']
        self.__div_filled_xpath       = env_data['div_filled_xpath']
        self.__next_block_xpath       = env_data['next_block_xpath']
        self.__answer_timeout_seconds = env_data['answer_timeout_seconds']
        self.__basic_xpath            = "//main"
    
    def init_as_coder(self, env_file='ENV.json'):
        """
        Инициализация дополнительных параметров для кодера
        """
        with open(env_file, "r", encoding="utf-8") as f:
            env_data = json.load(f)
        coder_md = env_data['coder_file']
        input_md = env_data['input_file']
        self.__prefix           = parse_md(input_md, 'Coder') + ' ' + parse_md(coder_md, 'Prefix')
        self.__postfix          = parse_md(coder_md, 'Postfix')
        self.__ans_button_xpath = env_data['next_block_button_xpath']
    
    def init_as_reviewer(self, env_file='ENV.json'):
        """
        Инициализация дополнительных параметров для проверяющего
        """
        with open(env_file, "r", encoding="utf-8") as f:
            env_data = json.load(f)
        reviewer_md = env_data['reviewer_file']
        self.__prefix = parse_md(reviewer_md, 'Text')
        self.__menu_button_xpath = env_data["menu_button_xpath"]
        self.__send_file_button_xpath = env_data["send_file_button_xpath"]
        self.__receive_text_xpath = env_data["next_block_ans_xpath"]
    
    def connect_to_browser(self):
        """
        Начальное подключение к браузеру и заход на страницу
        """
        p = sync_playwright().start()
        self.__browser = p.chromium.launch(
            headless=False,  # Поставить True для отключения окна
            slow_mo=50       # Замедление операций, чтобы можно было следить за тем, что происходит
        )

        context = self.__browser.new_context(
            viewport={'width': 1600, 'height': 900},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        with open(self.__cookies_file, "r", encoding="utf-8") as f:
            cookies = json.load(f) 
        context.add_cookies(cookies)
        context.grant_permissions(["clipboard-read", "clipboard-write"])

        self.__page = context.new_page()
        stealth_sync(self.__page)
        self.__page.goto(self.__website_link, timeout=20000)

        #Заходим на главную страницу
        self.__page.wait_for_selector(
            f"xpath={self.__div_empty_xpath}",
            timeout=15000
        )
        #Переходим на подстраницу, если нужно
        if self.__subpage_link:
            self.__page.goto(self.__subpage_link, timeout=20000)
            self.__page.wait_for_selector(
                f"xpath={self.__div_empty_xpath}",
                timeout=15000
            )
    
    def __wait_website_response(self, block_xpath, time_ms=2500):
        self.__page.wait_for_timeout(time_ms)
        current_hash = hashlib.sha256(self.__page.locator(block_xpath).inner_html().encode("utf-8")).hexdigest()
        start_time = time.time()
        while time.time() - start_time < self.__answer_timeout_seconds:
            self.__page.wait_for_timeout(time_ms)
            new_hash = hashlib.sha256(self.__page.locator(block_xpath).inner_html().encode("utf-8")).hexdigest()
            if new_hash != current_hash:
                current_hash = new_hash
            else:
                break

    def send_text_webpage(self, input_text, block_xpath):
        """
        Отправка сайту заданного текста и ожидание ответа
        """
        editor = self.__page.locator(self.__div_empty_xpath)
        editor.wait_for(state='visible')
        editor.click()
        editor.type(input_text)
        #Отправляем текст
        self.__page.wait_for_selector(
            f"xpath={self.__div_filled_xpath}",
            timeout=5000
        )
        editor = self.__page.locator(self.__div_filled_xpath)
        editor.focus()
        self.__page.keyboard.press('Enter')
        #Ждем ответа от сети
        self.__wait_website_response(block_xpath)
    
    def send_file_webpage(self, input_file_path):
        """
        Отправляет переданный файл на страницу
        """
        def handle_file_chooser(file_chooser):
            file_chooser.set_files(input_file_path)
        
        self.__page.wait_for_selector(
            f"xpath={self.__menu_button_xpath}",
            timeout=15000
        )
        menu_button = self.__page.locator(self.__menu_button_xpath)
        menu_button.click()
        self.__page.wait_for_timeout(800)
        self.__page.on('filechooser', handle_file_chooser)
        self.__page.wait_for_selector(
            f"xpath={self.__send_file_button_xpath}",
            timeout=15000
        )
        file_button = self.__page.locator(self.__send_file_button_xpath)
        file_button.click()
        self.__wait_website_response(self.__basic_xpath)
    
    def read_received_text(self, xpath):
        """
        Считывает полученный блок текста полностью
        """
        received_div = self.__page.locator(xpath)
        return received_div.text_content()

    def coder_exchange(self, input_text, result_file):
        """
        Обмен с сайтом со стороны кодера
        """
        #Форматирование исходного текста
        text_to_insert = self.__prefix + ' ' + input_text + ' ' + self.__postfix
        text_to_insert = text_to_insert.replace('\n', '')
        next_block_xpath = self.__next_block_xpath.format(input_text)
        ans_code_btn_xpath = next_block_xpath + self.__ans_button_xpath
        #Отправка и ожидание ответа
        self.send_text_webpage(text_to_insert, next_block_xpath)
        #Получение ответа путем копирования
        button = self.__page.locator(ans_code_btn_xpath)
        button.click()
        self.__page.wait_for_timeout(800)
        clipboard_data = self.__page.evaluate("() => navigator.clipboard.readText()")
        with open(result_file, 'w', encoding='utf-8') as f:
            f.write(clipboard_data)
        # save_running_data('running_data.json', 'coder_url', self.__page.url)
    
    def reviewer_exchange(self, input_file):
        """
        Обмен с сайтом со стороны проверяющего
        """
        self.send_file_webpage(input_file)
        self.send_text_webpage(self.__prefix, self.__basic_xpath)
        next_block_xpath = self.__next_block_xpath.format(self.__prefix[:20]) + self.__receive_text_xpath
        with open('review_data.md', 'w', encoding='utf-8') as f:
            f.write(self.read_received_text(next_block_xpath))

    def close_browser(self):
        """
        Конец взаимодействия, выход из браузера
        """
        self.__browser.close()
        

if __name__ == "__main__":
    wbc = WebsiteBasicConnector()
    # wbc.init_as_coder()
    wbc.init_as_reviewer()
    wbc.connect_to_browser()
    # input_text = ''
    result_file = ''
    wbc.reviewer_exchange(result_file)
    # wbc.coder_exchange(input_text, result_file)
    wbc.close_browser()