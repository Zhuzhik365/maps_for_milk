# Архитектура

## Если назначение внутри России

```text
origin RU → destination RU
  candidate 1: Yandex truck
  candidate 2: RZD/FAS rail
  candidate 3: balanced
```

## Если назначение вне России

```text
origin RU
  → Yandex truck до порта РФ
  → SeaRates до зарубежного порта
```

или

```text
origin RU
  → RZD/FAS rail до порта РФ
  → SeaRates до зарубежного порта
```

Backend сам перебирает несколько экспортных портов РФ и выбирает 3 лучших варианта.
