from playwright.sync_api import sync_playwright
import time
import json
import hashlib

def save_running_data(json_file, key, value):
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    data[key] = value
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f)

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
    
    def init_as_coder(self, env_file='ENV.json'):
        """
        Инициализация дополнительных параметров для кодера
        """
        with open(env_file, "r", encoding="utf-8") as f:
            env_data = json.load(f) 
        self.__prefix           = env_data['coder_prefix']
        self.__postfix          = env_data['coder_postfix']
        self.__ans_button_xpath = env_data['next_block_button_xpath']
    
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
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        with open(self.__cookies_file, "r", encoding="utf-8") as f:
            cookies = json.load(f) 
        context.add_cookies(cookies)
        context.grant_permissions(["clipboard-read", "clipboard-write"])

        self.__page = context.new_page()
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

    def exchange_text_webpage(self, input_text, result_file):
        """
        Обмен с сайтом заданным текстом и сохранение результата в файл
        """
        text_to_insert = self.__prefix + input_text + self.__postfix
        next_block_xpath = self.__next_block_xpath.format(input_text)
        ans_code_btn_xpath = next_block_xpath + self.__ans_button_xpath

        editor = self.__page.locator(self.__div_empty_xpath)
        editor.wait_for(state='visible')
        editor.click()
        editor.type(text_to_insert)
        #Отправляем текст
        self.__page.wait_for_selector(
            f"xpath={self.__div_filled_xpath}",
            timeout=5000
        )
        editor = self.__page.locator(self.__div_filled_xpath)
        editor.focus()
        self.__page.keyboard.press('Enter')
        #Ждем ответа от сети
        self.__page.wait_for_timeout(5000)
        current_hash = hashlib.sha256(self.__page.locator(next_block_xpath).inner_html().encode("utf-8")).hexdigest()
        start_time = time.time()
        while time.time() - start_time < self.__answer_timeout_seconds:
            self.__page.wait_for_timeout(2500)
            new_hash = hashlib.sha256(self.__page.locator(next_block_xpath).inner_html().encode("utf-8")).hexdigest()
            if new_hash != current_hash:
                current_hash = new_hash
            else:
                break
        save_running_data('running_data.json', 'coder_url', self.__page.url)
        #Получаем ответ его и считываем в файл
        button = self.__page.locator(ans_code_btn_xpath)
        button.click()
        self.__page.wait_for_timeout(800)
        clipboard_data = self.__page.evaluate("() => navigator.clipboard.readText()")
        with open(result_file, 'w', encoding='utf-8') as f:
            f.write(clipboard_data)

    def close_browser(self):
        """
        Конец взаимодействия, выход из браузера
        """
        self.__browser.close()
        

if __name__ == "__main__":
    wbc = WebsiteBasicConnector()
    wbc.init_as_coder()
    wbc.connect_to_browser()
    input_text = ''
    result_file = ''
    wbc.exchange_text_webpage(input_text, result_file)
    wbc.close_browser()