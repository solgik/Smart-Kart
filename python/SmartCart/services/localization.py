"""Migrate built-in legacy display labels while retaining account and item IDs."""
from pathlib import Path
import json
import re


def migrate_korean(conn):
    aliases = json.loads(Path(__file__).with_name('legacy-ko.json').read_text(encoding='utf-8'))
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    # Resolve any already-translated catalog duplicate before updating its unique name.
    if 'catalog_products' in tables:
        for old, new in aliases.items():
            legacy = conn.execute('SELECT id FROM catalog_products WHERE name=?', (old,)).fetchone()
            current = conn.execute('SELECT id FROM catalog_products WHERE name=?', (new,)).fetchone()
            if legacy and current and legacy[0] != current[0]:
                if 'personal_items' in tables:
                    conn.execute('UPDATE personal_items SET product_id=? WHERE product_id=?', (legacy[0], current[0]))
                conn.execute('DELETE FROM catalog_products WHERE id=?', (current[0],))
    columns = {'supermarket_shelves': ['area'], 'catalog_products': ['name', 'category'],
               'personal_items': ['name'], 'shopping_items': ['name'], 'demo_users': ['name'],
               'pairing_state': ['pending_name', 'bound_name']}
    for table, names in columns.items():
        if table not in tables:
            continue
        for column in names:
            for old, new in aliases.items():
                conn.execute(f'UPDATE "{table}" SET "{column}"=? WHERE "{column}"=?', (new, old))
    if 'product_locations' in tables:
        for old, new in aliases.items():
            legacy = conn.execute('SELECT shelf_code FROM product_locations WHERE product_name=?', (old,)).fetchone()
            if legacy:
                conn.execute('DELETE FROM product_locations WHERE product_name=?', (new,))
                conn.execute('UPDATE product_locations SET product_name=? WHERE product_name=?', (new, old))

    if 'simulation_state' in tables:
        def localize(value):
            if isinstance(value, str):
                return re.sub(r'[\u4e00-\u9fff]+', lambda m: aliases.get(m.group(), m.group()), value)
            if isinstance(value, list):
                return [localize(v) for v in value]
            if isinstance(value, dict):
                return {k: localize(v) for k, v in value.items()}
            return value
        for row in conn.execute('SELECT id,payload FROM simulation_state').fetchall():
            conn.execute('UPDATE simulation_state SET payload=? WHERE id=?',
                         (json.dumps(localize(json.loads(row[1])), ensure_ascii=False), row[0]))
