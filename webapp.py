"""Local classroom web server; no external Python dependencies."""
import json
import os
import urllib.request
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from mealplanner.database import Database
from mealplanner.services import GoalService, MealService
from mealplanner.strategy import RenalLimits
from mealplanner.vision import FakeVisionService

ROOT = Path(__file__).resolve().parent
USERS = ('Alex', 'Jordan', 'Sam')
FIELDS = ('name', 'calories', 'portion', 'sodium_mg', 'potassium_mg', 'phosphorus_mg')


def serve():
    db = Database(str(ROOT / 'web_demo.db'))
    meals, goals = MealService(db), GoalService(db)
    db._conn.execute('CREATE TABLE IF NOT EXISTS extras (id INTEGER PRIMARY KEY, protein REAL, carbs REAL, fat REAL)')
    db._conn.execute('CREATE TABLE IF NOT EXISTS settings (user TEXT, day TEXT, water INTEGER, PRIMARY KEY(user,day))')
    db._conn.commit()

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == '/':
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write((ROOT / 'index.html').read_bytes())
            else:
                self.send_json({'error': 'Not found'}, 404)

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length', 0))
                if size > 12_000_000:
                    raise ValueError('Upload too large')
                p = json.loads(self.rfile.read(size))
                u, day = p['user'], p['day']
                if u not in USERS:
                    raise ValueError('Unknown demo account')
                date.fromisoformat(day)
                action = p['action']
                if action in ('edit', 'delete', 'undo', 'redo'):
                    mid = int(p['id'])
                    if mid not in [i for i, _ in db.get_meals(u, day)]:
                        raise ValueError('Meal not found')
                if action == 'add':
                    data = p['meal']
                    mid = meals.log_meal(u, day, **{k: data[k] for k in FIELDS if k in data})
                    db._conn.execute('INSERT INTO extras VALUES (?,?,?,?)', (mid, *[float(data.get(k, 0)) for k in ('protein','carbs','fat')]))
                elif action == 'edit':
                    meals.edit_meal(mid, **{k: v for k,v in p['meal'].items() if k in FIELDS})
                elif action == 'delete':
                    db._conn.execute('DELETE FROM meals WHERE id=?', (mid,))
                    db._conn.execute('DELETE FROM extras WHERE id=?', (mid,))
                    meals._sessions.pop(mid, None)
                elif action in ('undo','redo'):
                    if not getattr(meals, action)(mid):
                        raise ValueError('No more edits to '+action)
                elif action == 'goal':
                    goals.set_goal(u, float(p['value']))
                elif action == 'weight':
                    goals.log_weight(u, day, float(p['value']))
                elif action == 'water':
                    db._conn.execute('INSERT OR REPLACE INTO settings VALUES (?,?,?)', (u,day,max(0,int(p['value']))))
                elif action == 'simulate':
                    return self.send_json({'foods': FakeVisionService().analyze('photo.jpg')})
                elif action == 'recognize':
                    key = os.environ.get('OPENAI_API_KEY')
                    if not key:
                        raise ValueError('Real recognition requires OPENAI_API_KEY. Use demo scan instead.')
                    payload = {'model': os.environ.get('VISION_MODEL','gpt-4.1-mini'), 'messages':[{'role':'user','content':[{'type':'text','text':'Estimate foods visible in this image. Return JSON object with foods array, each with name, calories, portion, protein, carbs, fat, sodium_mg, potassium_mg, phosphorus_mg. All numbers nonnegative, macros in grams, minerals in mg. Estimates only.'},{'type':'image_url','image_url':{'url':p['image']}}]}], 'response_format':{'type':'json_object'}}
                    req = urllib.request.Request('https://api.openai.com/v1/chat/completions', json.dumps(payload).encode(), {'Authorization':'Bearer '+key,'Content-Type':'application/json'})
                    with urllib.request.urlopen(req, timeout=60) as response:
                        result = json.load(response)
                    return self.send_json(json.loads(result['choices'][0]['message']['content']))
                elif action == 'barcode':
                    code = str(p['code'])
                    if not code.isdigit():
                        raise ValueError('Enter numeric barcode')
                    req = urllib.request.Request('https://world.openfoodfacts.org/api/v2/product/'+code+'.json', headers={'User-Agent':'ClassroomMealPlanner/1.0'})
                    with urllib.request.urlopen(req, timeout=15) as response:
                        product = json.load(response).get('product')
                    if not product:
                        raise ValueError('Product not found')
                    n = product.get('nutriments', {})
                    return self.send_json({'foods':[{'name':product.get('product_name') or 'Packaged food','portion':1,'calories':n.get('energy-kcal_100g',0),'protein':n.get('proteins_100g',0),'carbs':n.get('carbohydrates_100g',0),'fat':n.get('fat_100g',0),'sodium_mg':1000*n.get('sodium_100g',0)}]})
                elif action != 'state':
                    raise ValueError('Unknown action')
                db._conn.commit()
                rows=[]
                for i,m in db.get_meals(u,day):
                    extra=db._conn.execute('SELECT protein,carbs,fat FROM extras WHERE id=?',(i,)).fetchone() or (0,0,0)
                    rows.append(dict(id=i, **{k:getattr(m,k) for k in FIELDS}, **dict(zip(('protein','carbs','fat'),extra))))
                water=db._conn.execute('SELECT water FROM settings WHERE user=? AND day=?',(u,day)).fetchone()
                meals.set_strategy(RenalLimits())
                week=[{'day':str(d),'calories':meals.daily_totals(u,str(d))['calories']} for d in [date.fromisoformat(day)-timedelta(days=i) for i in range(6,-1,-1)]]
                self.send_json(dict(meals=rows, totals=meals.daily_totals(u,day), goal=goals.get_goal(u) or 2000, weights=goals.weight_history(u), water=water[0] if water else 0, renal=meals.progress(u,day)['exceeded'], week=week))
            except Exception as exc:
                db._conn.rollback()
                self.send_json({'error':str(exc)},400)

    server = HTTPServer(('127.0.0.1', 8000), Handler)
    print('Meal Planner: http://127.0.0.1:8000', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        db._conn.close()


if __name__ == '__main__':
    serve()
