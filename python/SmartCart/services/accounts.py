from flask import session
import secrets
import time


class AccountService:
    def __init__(self,get_db):
        self.db=get_db

    def init_schema(self,conn):
        conn.execute('''CREATE TABLE IF NOT EXISTS demo_users(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at INTEGER NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS catalog_products(
            id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, category TEXT NOT NULL,
            shelf_code TEXT, FOREIGN KEY(shelf_code) REFERENCES supermarket_shelves(shelf_code))''')
        conn.execute('''INSERT OR IGNORE INTO catalog_products(name,category,shelf_code)
            SELECT p.product_name,s.area,p.shelf_code FROM product_locations p
            JOIN supermarket_shelves s ON s.shelf_code=p.shelf_code''')
        conn.executemany('INSERT OR IGNORE INTO catalog_products(name,category,shelf_code) VALUES(?,?,?)',
                         [('음료','음료 코너','E01'),('간식','식품 코너','D02')])
        conn.execute('''CREATE TABLE IF NOT EXISTS personal_items(
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, product_id INTEGER, name TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99), purchased INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES demo_users(id),
            FOREIGN KEY(product_id) REFERENCES catalog_products(id))''')
        conn.execute('CREATE INDEX IF NOT EXISTS personal_items_owner ON personal_items(user_id)')
        conn.execute('CREATE TABLE IF NOT EXISTS mvp_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)')

    def profile(self,user_id=None):
        user_id=user_id or session.get('demo_user_id')
        if not isinstance(user_id,str):return None
        with self.db() as conn:
            row=conn.execute('SELECT id,name FROM demo_users WHERE id=?',(user_id,)).fetchone()
            return dict(row) if row else None

    def create_demo(self,name='체험 사용자',inherit=False,new=False):
        existing=self.profile()
        if existing and not new:return existing
        if not new and session.get('last_demo_user_id'):
            returning=self.profile(session['last_demo_user_id'])
            if returning:
                session['demo_user_id']=returning['id'];session.permanent=True;return returning
        if not isinstance(name,str) or not 1<=len(name.strip())<=24:raise ValueError('체험 계정 이름 길이 1–24 자.')
        user_id=secrets.token_hex(16)
        with self.db() as conn:
            conn.execute('INSERT INTO demo_users VALUES(?,?,?)',(user_id,name.strip(),int(time.time())))
            imported=conn.execute("SELECT value FROM mvp_metadata WHERE key='legacy_imported'").fetchone()
            if inherit and not imported:
                old=conn.execute('SELECT name,purchased FROM shopping_items ORDER BY id').fetchall()
                for row in old:
                    product=conn.execute('SELECT id FROM catalog_products WHERE name=?',(row['name'],)).fetchone()
                    conn.execute('INSERT INTO personal_items VALUES(?,?,?,?,?,?,?)',
                                 (secrets.token_hex(12),user_id,product['id'] if product else None,row['name'],1,row['purchased'],int(time.time())))
                conn.execute("INSERT INTO mvp_metadata VALUES('legacy_imported',?)",(user_id,))
        session['demo_user_id']=user_id;session.permanent=True
        return {'id':user_id,'name':name.strip()}

    def ensure_demo(self):
        return self.profile() or self.create_demo()

    def catalog(self,query=''):
        if not isinstance(query,str) or len(query)>100:raise ValueError('검색어가 너무 깁니다.')
        with self.db() as conn:
            rows=conn.execute('''SELECT p.id,p.name,p.category,p.shelf_code,s.map_x,s.map_y FROM catalog_products p
                LEFT JOIN supermarket_shelves s ON s.shelf_code=p.shelf_code
                WHERE instr(p.name,?)>0 OR instr(p.category,?)>0 OR instr(COALESCE(p.shelf_code,''),?)>0
                ORDER BY p.category,p.id LIMIT 100''',(query,query,query)).fetchall()
        return [dict(row) for row in rows]

    def items(self,user_id):
        if not user_id:return []
        with self.db() as conn:
            rows=conn.execute('''SELECT i.*,p.category,p.shelf_code,s.area,s.map_x,s.map_y FROM personal_items i
                LEFT JOIN catalog_products p ON p.id=i.product_id
                LEFT JOIN supermarket_shelves s ON s.shelf_code=p.shelf_code
                WHERE i.user_id=? ORDER BY i.created_at,i.rowid''',(user_id,)).fetchall()
        return [{'id':r['id'],'product_id':r['product_id'],'name':r['name'],'category':r['category'] or '미분류',
                 'quantity':r['quantity'],'purchased':bool(r['purchased']),
                 'location':({'area':r['area'],'shelf_code':r['shelf_code'],'x':r['map_x'],'y':r['map_y']}
                             if r['area'] else None)} for r in rows]

    @staticmethod
    def quantity(value):
        if type(value) is not int or not 1<=value<=99:raise ValueError('상품 수량 범위 1–99 정수.')
        return value

    def add(self,user_id,name=None,product_id=None,quantity=1):
        quantity=self.quantity(quantity)
        with self.db() as conn:
            product=None
            if product_id is not None:
                if type(product_id) is not int:raise ValueError('상품 번호가 올바르지 않습니다.')
                product=conn.execute('SELECT * FROM catalog_products WHERE id=?',(product_id,)).fetchone()
                if not product:raise ValueError('상품이 존재하지 않습니다.')
                name=product['name']
            if not isinstance(name,str) or not 1<=len(name.strip())<=100:raise ValueError('상품명 길이 1–100 자.')
            name=name.strip()
            if not product:product=conn.execute('SELECT * FROM catalog_products WHERE name=?',(name,)).fetchone()
            old=conn.execute('SELECT id,quantity FROM personal_items WHERE user_id=? AND name=?',(user_id,name)).fetchone()
            if old:
                total=self.quantity(old['quantity']+quantity)
                conn.execute('UPDATE personal_items SET quantity=?,purchased=0 WHERE id=? AND user_id=?',(total,old['id'],user_id))
            else:
                conn.execute('INSERT INTO personal_items VALUES(?,?,?,?,?,?,?)',
                             (secrets.token_hex(12),user_id,product['id'] if product else None,name,quantity,0,int(time.time())))

    def update(self,user_id,item_id,data):
        if not isinstance(data,dict):raise ValueError('올바르지 않은 상품 수정 요청입니다.')
        with self.db() as conn:
            row=conn.execute('SELECT * FROM personal_items WHERE id=? AND user_id=?',(str(item_id),user_id)).fetchone()
            if not row:raise ValueError('상품이 없거나 현재 계정의 상품이 아닙니다.')
            quantity=self.quantity(data.get('quantity',row['quantity']))
            purchased=data.get('purchased',bool(row['purchased']))
            if type(purchased) is not bool:raise ValueError('완료 상태는 불리언 값이어야 합니다.')
            conn.execute('UPDATE personal_items SET quantity=?,purchased=? WHERE id=? AND user_id=?',(quantity,int(purchased),str(item_id),user_id))

    def delete(self,user_id,item_id):
        with self.db() as conn:
            cursor=conn.execute('DELETE FROM personal_items WHERE id=? AND user_id=?',(str(item_id),user_id))
            if not cursor.rowcount:raise ValueError('상품이 없거나 현재 계정의 상품이 아닙니다.')
