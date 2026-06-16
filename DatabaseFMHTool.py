import json
import requests
from typing import Dict, Any, List, Tuple
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

BACKEND_URL = "http://localhost:8083"
MATERIALS_JSON_FILE_PATH = "materials.json"
TESTS_JSON_FILE_PATH = "tests.json"
DELAY_BETWEEN_REQUESTS = 0.2

class DataUploader:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.materials_endpoint = f"{self.base_url}/api/v1/cards/process"
        self.tests_endpoint = f"{self.base_url}/api/v1/tests"

    def parse_materials_json(self, file_path: str) -> Dict[str, Any]:
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            logger.info(f"Успешно загружен JSON файл с материалами: {file_path}")
            return data
        except FileNotFoundError:
            logger.error(f"Файл не найден: {file_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга JSON: {e}")
            raise

    def prepare_material_data(self, material_id: str, material_data: Dict[str, Any]) -> Dict[str, Any]:
        """Подготовка данных материала для отправки на бэкенд"""
        full_description = '\n'.join(material_data.get('fullDesc', []))

        category_mapping = {
            'ACCIDENT': 'ACCIDENT',
            'DANGEROUS': 'DANGEROUS',
            'ROAD_HAZARD': 'ROAD_HAZARD',
            'INFRASTRUCTURE': 'INFRASTRUCTURE'
        }

        category = material_data.get('category', 'ACCIDENT')

        return {
            'title': material_data.get('title', ''),
            'shortDescription': material_data.get('shortDesc', ''),
            'fullDescription': full_description,
            'category': category_mapping.get(category, 'ACCIDENT'),
            'sources': material_data.get('source', '')
        }

    def send_material_to_backend(self, material_data: Dict[str, Any], retry_count: int = 3) -> bool:
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        for attempt in range(retry_count):
            try:
                response = requests.post(
                    self.materials_endpoint,
                    json=material_data,
                    headers=headers,
                    timeout=10
                )

                if response.status_code == 200 or response.status_code == 201:
                    logger.info(f"✅ Успешно отправлен материал: {material_data['title']}")
                    return True
                else:
                    logger.warning(
                        f"Попытка {attempt + 1}/{retry_count}. "
                        f"Ошибка {response.status_code}: {response.text}"
                    )

            except requests.exceptions.RequestException as e:
                logger.error(f"Попытка {attempt + 1}/{retry_count}. Ошибка запроса: {e}")

            if attempt < retry_count - 1:
                wait_time = 2 ** attempt
                logger.info(f"Повторная попытка через {wait_time} секунд...")
                time.sleep(wait_time)

        logger.error(f"❌ Не удалось отправить материал после {retry_count} попыток: {material_data['title']}")
        return False

    def process_materials(self, json_file_path: str, delay: float = 0.5) -> Tuple[int, int]:
        data = self.parse_materials_json(json_file_path)

        if not data:
            logger.error("Нет материалов для обработки")
            return 0, 0

        total = len(data)
        success = 0
        failed = 0
        failed_materials = []

        logger.info(f"📊 Начинаем обработку {total} материалов")
        logger.info("=" * 60)

        for material_id, material_data in data.items():
            title = material_data.get('title', f'Материал {material_id}')
            logger.info(f"\n[{material_id}/{total}] Обработка материала: {title}")

            try:
                request_data = self.prepare_material_data(material_id, material_data)

                if self.send_material_to_backend(request_data):
                    success += 1
                else:
                    failed += 1
                    failed_materials.append(title)

            except Exception as e:
                logger.error(f"  ❌ Ошибка при обработке материала {material_id}: {e}")
                failed += 1
                failed_materials.append(title)

            if int(material_id) < total:
                time.sleep(delay)

        return success, failed, failed_materials

    def parse_tests_json(self, file_path: str) -> List[Dict[str, Any]]:
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            logger.info(f"Успешно загружен JSON файл с тестами: {file_path}")

            if isinstance(data, dict) and 'tests' in data:
                tests = data['tests']
                logger.info(f"Найдено {len(tests)} тестов в поле 'tests'")
                return tests
            elif isinstance(data, list):
                logger.info(f"Найдено {len(data)} тестов в корневом массиве")
                return data
            else:
                logger.error(f"Неизвестная структура JSON: {type(data)}")
                return []

        except FileNotFoundError:
            logger.error(f"Файл не найден: {file_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга JSON: {e}")
            raise

    def prepare_test_data(self, test_data: Dict[str, Any]) -> Dict[str, Any]:
        title = test_data.get('title', '')
        if not title:
            raise ValueError("Отсутствует обязательное поле 'title'")

        questions = test_data.get('questions', '')
        if not questions:
            raise ValueError(f"Отсутствует обязательное поле 'questions' для теста '{title}'")

        answer_mask = test_data.get('answerMask', '')
        if not answer_mask:
            raise ValueError(f"Отсутствует обязательное поле 'answerMask' для теста '{title}'")

        return {
            'title': title,
            'questions': questions,
            'answerMask': answer_mask
        }

    def send_test_to_backend(self, test_data: Dict[str, Any], retry_count: int = 3) -> bool:
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        for attempt in range(retry_count):
            try:
                response = requests.post(
                    self.tests_endpoint,
                    json=test_data,
                    headers=headers,
                    timeout=10
                )

                if response.status_code == 200 or response.status_code == 201:
                    logger.info(f"✅ Успешно отправлен тест: {test_data['title']}")
                    return True
                else:
                    logger.warning(
                        f"Попытка {attempt + 1}/{retry_count}. "
                        f"Ошибка {response.status_code}: {response.text}"
                    )

            except requests.exceptions.RequestException as e:
                logger.error(f"Попытка {attempt + 1}/{retry_count}. Ошибка запроса: {e}")

            if attempt < retry_count - 1:
                wait_time = 2 ** attempt
                logger.info(f"Повторная попытка через {wait_time} секунд...")
                time.sleep(wait_time)

        logger.error(f"❌ Не удалось отправить тест после {retry_count} попыток: {test_data['title']}")
        return False

    def process_tests(self, json_file_path: str, delay: float = 0.5) -> Tuple[int, int, List[str]]:
        tests = self.parse_tests_json(json_file_path)

        if not tests:
            logger.error("Нет тестов для обработки")
            return 0, 0, []

        total = len(tests)
        success = 0
        failed = 0
        failed_tests = []

        logger.info(f"📊 Начинаем обработку {total} тестов")
        logger.info("=" * 60)

        for index, test_data in enumerate(tests, 1):
            title = test_data.get('title', f'Тест {index}')
            logger.info(f"\n[{index}/{total}] Обработка теста: {title}")

            try:
                request_data = self.prepare_test_data(test_data)

                questions_count = len([q for q in request_data['questions'].split('\n') if q.strip() and q[0].isdigit()])
                logger.info(f"  📝 Вопросов: {questions_count}")
                logger.info(f"  🔑 Маска ответов: {request_data['answerMask']}")

                if self.send_test_to_backend(request_data):
                    success += 1
                else:
                    failed += 1
                    failed_tests.append(title)

            except ValueError as e:
                logger.error(f"  ❌ Ошибка валидации: {e}")
                failed += 1
                failed_tests.append(title)
            except Exception as e:
                logger.error(f"  ❌ Неожиданная ошибка: {e}")
                failed += 1
                failed_tests.append(title)

            if index < total:
                time.sleep(delay)

        return success, failed, failed_tests

    def upload_all(self, materials_file: str, tests_file: str, delay: float = 0.5) -> None:
        logger.info("🚀 ЗАПУСК СКРИПТА ДЛЯ ЗАГРУЗКИ ДАННЫХ")
        logger.info("=" * 60)

        logger.info("\n📦 ЗАГРУЗКА МАТЕРИАЛОВ")
        logger.info("=" * 40)

        try:
            materials_success, materials_failed, failed_materials = self.process_materials(
                materials_file, delay
            )
        except Exception as e:
            logger.error(f"Ошибка при загрузке материалов: {e}")
            materials_success, materials_failed = 0, 0
            failed_materials = []

        logger.info("\n📝 ЗАГРУЗКА ТЕСТОВ")
        logger.info("=" * 40)

        try:
            tests_success, tests_failed, failed_tests = self.process_tests(
                tests_file, delay
            )
        except Exception as e:
            logger.error(f"Ошибка при загрузке тестов: {e}")
            tests_success, tests_failed = 0, 0
            failed_tests = []

        logger.info("\n" + "=" * 60)
        logger.info("📊 ИТОГОВЫЙ ОТЧЕТ")
        logger.info("=" * 60)

        logger.info("\n📦 МАТЕРИАЛЫ:")
        logger.info(f"  ✅ Успешно отправлено: {materials_success}")
        logger.info(f"  ❌ Ошибок: {materials_failed}")

        if failed_materials:
            logger.info(f"\n  ❌ Список неотправленных материалов:")
            for name in failed_materials:
                logger.info(f"    - {name}")

        logger.info("\n📝 ТЕСТЫ:")
        logger.info(f"  ✅ Успешно отправлено: {tests_success}")
        logger.info(f"  ❌ Ошибок: {tests_failed}")

        if failed_tests:
            logger.info(f"\n  ❌ Список неотправленных тестов:")
            for name in failed_tests:
                logger.info(f"    - {name}")

        logger.info("\n" + "=" * 60)

        total_success = materials_success + tests_success
        total_failed = materials_failed + tests_failed

        if total_failed == 0:
            logger.info("🎉 ВСЕ ДАННЫЕ УСПЕШНО ЗАГРУЖЕНЫ!")
        else:
            logger.warning(f"⚠️ Загружено: {total_success}, Ошибок: {total_failed}")

def main():

    uploader = DataUploader(BACKEND_URL)
    uploader.upload_all(
        materials_file=MATERIALS_JSON_FILE_PATH,
        tests_file=TESTS_JSON_FILE_PATH,
        delay=DELAY_BETWEEN_REQUESTS
    )

if __name__ == "__main__":
    main()