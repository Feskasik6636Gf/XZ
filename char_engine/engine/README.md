# Движок персонажей

Делает новых персонажей в стиле 6 готовых (силач, Мико, блондин, бабушка, атлет, женщина):
толстый тёмный контур, плоские цвета с одной мягкой тенью, та же голова, глаза, руки и свет.
Стиль зашит в движок, меняются только параметры персонажа.

## Как это устроено

- `engine/config.py`: все параметры, палитры (кожа, волосы, ткани), случайный персонаж.
- `engine/body.py`: один параметрический скелет. Тело, голова, нос, волосы, борода, одежда и аксессуары
  собираются из одних и тех же деталей, конфиг меняет только размеры, суставы и формы.
- `engine/rig.py`: цвета, контуры, кости, лицо (глаза, брови, рот) и эмоции.
- `engine/render.py`: 11 ракурсов и 6 поз, PNG с прозрачным фоном.

## Команды

Запуск из папки `friend-character`:

```
sh generate --name babka --age old --gender female --body fat --hair gray --hair-style bun --top dress --top-color purple --acc glasses --emotion happy
sh generate --config my_hero.json
sh generate --random --seed 7
sh generate --random --age child
sh generate --crowd 10 --seed 100
```

Каждый персонаж сохраняется в `characters/<имя>/`:
`config.json`, `parts.npz`, `views/*.png` (11 ракурсов), `poses/*.png` (6 поз), `sheet.jpg` (всё на одном листе).
Толпа ещё делает общую картинку `characters/crowd_<seed>_lineup.png`.

## Параметры

| Что | Ключ | Значения |
|---|---|---|
| Возраст | `--age` | child, teen, adult, old (старик: морщины, седина, сутулость) |
| Пол | `--gender` | male, female |
| Телосложение | `--body` | normal, muscular, thin, fat, tall, short, broad, longarms (можно через запятую) |
| Ползунки | `--height --muscle --fat --shoulders --arm-length --leg-length --width` | числа, например `--fat 0.4` |
| Кожа | `--skin` | 0 (светлая) … 1 (тёмная), light, medium, tan, brown, dark или `#hex` |
| Лицо | `--face-shape --face-width --nose --eyes --eye-color --brows` | oval/round/square/long; straight/small/long/bulb/hook/wide; normal/big/narrow |
| Борода | `--beard --moustache` | none, stubble, short, full, goatee |
| Детали | `--freckles --scar --wrinkles` | scar: cheek, brow; wrinkles: yes/no |
| Волосы | `--hair` (цвет), `--hair-style` | black, brown, blond, red, ginger, gray, white…; bald, buzz, short, quiff, curly, ponytail, bun, long, bob |
| Одежда | `--top --bottom --shoes` | tank, tshirt, longsleeve, jacket, uniform, dress; pants, shorts, capri, skirt; sneakers, boots, slides |
| Цвета | `--top-color --bottom-color --shoes-color --accent` | red, blue, navy, teal, green… или `#hex`; accent: полоски, манжеты, козырёк |
| Аксессуары | `--acc` | belt, bracelets, glasses, cap, beanie |
| Эмоция | `--emotion` | neutral, happy, angry, scared, calm, surprised, crying, sad, laughing |
| Что рендерить | `--views --poses` | по умолчанию все |

Ракурсы: front, back, left, right, 34_left, 34_right, face, face_34, top, bottom, lineup.
Позы: stand, walk, run, sit, arms_up, surprised.

## JSON-конфиг

```json
{
  "name": "hero",
  "age": "adult", "gender": "male", "body": ["muscular"],
  "skin": 0.55,
  "face": {"shape": "square", "beard": "full", "nose": "straight", "eye_color": "brown"},
  "hair": {"style": "buzz", "color": "dark"},
  "outfit": {"top": "tank", "bottom": "pants", "shoes": "sneakers",
             "colors": {"top": "red", "bottom": "navy", "shoes": "white", "accent": "white"}},
  "accessories": ["bracelets"],
  "emotion": "angry"
}
```

Всё, что не указано, берётся по умолчанию.
