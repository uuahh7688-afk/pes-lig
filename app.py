import json
import random
import re
from flask import Flask, jsonify, render_template, request
import os

app = Flask(__name__)

print("Futbolcu verileri yükleniyor...")
with open('futbolcular.json', 'r', encoding='utf-8') as f:
    futbolcular_data = json.load(f)

CACHED_PACK_NAMES = list(futbolcular_data.keys())

try:
    with open('epic_futbolcular_hepsi.json', 'r', encoding='utf-8') as f:
        epic_data = json.load(f)
        if not isinstance(epic_data, list):
            epic_data = []
except FileNotFoundError:
    epic_data = []

try:
    with open('tum_ozel_futbolcular_hepsi.json', 'r', encoding='utf-8') as f:
        big_time_data = json.load(f)
        if not isinstance(big_time_data, list):
            big_time_data = []
except FileNotFoundError:
    big_time_data = []

def extract_year(pack_name):
    match = re.search(r'(20\d{2}|\b\d{2}\b)', pack_name)
    if match:
        year_str = match.group(0)
        if len(year_str) == 2:
            return "20" + year_str
        return year_str
    return "Diğer"

POSITION_GROUPS = {
    "Kaleci": ["GK"],
    "Defans": ["CB", "LB", "RB", "LWB", "RWB"],
    "Orta Saha": ["DMF", "CMF", "AMF", "LMF", "RMF", "LM", "RM"],
    "Forvet": ["CF", "SS", "LWF", "RWF", "ST"]
}

STATE_FILE = 'game_state.json'

def load_game_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {
        "p1_coins": 100000,
        "p2_coins": 100000,
        "p1_squad": [],
        "p2_squad": [],
        "market": [],
        "teams": {
            "1": {"name": "312.5", "P": 0, "O": 0, "G": 0, "UZ": 0, "PENS": 0, "M": 0, "AG": 0, "YG": 0},
            "2": {"name": "Abo Cumba FC", "P": 0, "O": 0, "G": 0, "UZ": 0, "PENS": 0, "M": 0, "AG": 0, "YG": 0}
        },
        "goal_kings": [],   
        "assist_kings": [], 
        "match_history": [] 
    }

def save_game_state():
    try:
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(game_state, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Kayıt hatası: {e}")

game_state = load_game_state()

@app.route('/')
def index():
    years = [str(y) for y in range(2022, 2027)]
    categories = list(POSITION_GROUPS.keys())
    return render_template('index.html', packs=CACHED_PACK_NAMES, years=years, categories=categories, 
                           has_epic=bool(epic_data), has_big_time=bool(big_time_data))

@app.route('/api/state', methods=['GET'])
def get_state():
    return jsonify(game_state)

@app.route('/api/update-budget', methods=['POST'])
def update_budget():
    data = request.get_json() or {}
    player_id = data.get('player_id')
    new_coins = int(data.get('coins', 0))

    if player_id == 1:
        game_state['p1_coins'] = new_coins
    elif player_id == 2:
        game_state['p2_coins'] = new_coins
    else:
        return jsonify({'success': False, 'error': 'Geçersiz oyuncu!'}), 400

    save_game_state()
    return jsonify({'success': True, 'message': f'Oyuncu {player_id} bütçesi güncellendi!'})

@app.route('/api/update-match', methods=['POST'])
def update_match():
    data = request.get_json() or {}
    t1_score = int(data.get('t1_score', 0))
    t2_score = int(data.get('t2_score', 0))
    win_type = data.get('win_type') 
    winner_id = str(data.get('winner_id')) 

    t1 = game_state['teams']['1']
    t2 = game_state['teams']['2']

    t1['O'] += 1
    t2['O'] += 1
    t1['AG'] += t1_score
    t1['YG'] += t2_score
    t2['AG'] += t2_score
    t2['YG'] += t1_score

    loser_id = '2' if winner_id == '1' else '1'
    winner_team = game_state['teams'][winner_id]
    loser_team = game_state['teams'][loser_id]

    desc_type = ""
    if win_type == 'normal':
        winner_team['G'] += 1
        winner_team['P'] += 3
        loser_team['M'] += 1
        desc_type = "Normal Süre (3 Puan)"
    elif win_type == 'uzatma':
        winner_team['UZ'] += 1
        winner_team['P'] += 2
        loser_team['M'] += 1
        desc_type = "Uzatmalarda (2 Puan)"
    elif win_type == 'penalti':
        winner_team['PENS'] += 1
        winner_team['P'] += 1
        loser_team['M'] += 1
        desc_type = "Penaltılarda (1 Puan)"

    match_summary = f"{t1['name']} {t1_score} - {t2_score} {t2['name']} ({winner_team['name']} kazandı - {desc_type})"
    game_state['match_history'].insert(0, match_summary)

    save_game_state()
    return jsonify({'success': True, 'message': 'Maç skoru ve puanlar kaydedildi!'})

@app.route('/api/reset-league', methods=['POST'])
def reset_league():
    for tid in ['1', '2']:
        game_state['teams'][tid].update({"P": 0, "O": 0, "G": 0, "UZ": 0, "PENS": 0, "M": 0, "AG": 0, "YG": 0})
    game_state['goal_kings'] = []
    game_state['assist_kings'] = []
    game_state['match_history'] = []
    save_game_state()
    return jsonify({'success': True, 'message': 'Lig tablosu, krallıklar ve maç geçmişi sıfırlandı!'})

@app.route('/api/add-goal', methods=['POST'])
def add_goal():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    team_id = str(data.get('team_id'))
    goals = int(data.get('goals', 1))
    res_url = data.get('res_url', '')
    mevki = data.get('mevki', '')
    reyting = data.get('reyting', '')

    existing = next((item for item in game_state['goal_kings'] if item['player_name'] == player_name and item['team_id'] == team_id), None)
    if existing:
        existing['goals'] += goals
        if res_url: existing['res_url'] = res_url
    else:
        game_state['goal_kings'].append({'player_name': player_name, 'team_id': team_id, 'goals': goals, 'res_url': res_url, 'mevki': mevki, 'reyting': reyting})
    
    game_state['goal_kings'].sort(key=lambda x: x['goals'], reverse=True)
    save_game_state()
    return jsonify({'success': True, 'message': 'Gol eklendi!'})

@app.route('/api/add-assist', methods=['POST'])
def add_assist():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    team_id = str(data.get('team_id'))
    assists = int(data.get('assists', 1))
    res_url = data.get('res_url', '')
    mevki = data.get('mevki', '')
    reyting = data.get('reyting', '')

    existing = next((item for item in game_state['assist_kings'] if item['player_name'] == player_name and item['team_id'] == team_id), None)
    if existing:
        existing['assists'] += assists
        if res_url: existing['res_url'] = res_url
    else:
        game_state['assist_kings'].append({'player_name': player_name, 'team_id': team_id, 'assists': assists, 'res_url': res_url, 'mevki': mevki, 'reyting': reyting})
    
    game_state['assist_kings'].sort(key=lambda x: x['assists'], reverse=True)
    save_game_state()
    return jsonify({'success': True, 'message': 'Asist eklendi!'})

@app.route('/api/remove-king', methods=['POST'])
def remove_king():
    data = request.get_json() or {}
    k_type = data.get('type')
    player_name = data.get('player_name')
    team_id = str(data.get('team_id'))

    if k_type == 'goal':
        game_state['goal_kings'] = [x for x in game_state['goal_kings'] if not (x['player_name'] == player_name and x['team_id'] == team_id)]
    else:
        game_state['assist_kings'] = [x for x in game_state['assist_kings'] if not (x['player_name'] == player_name and x['team_id'] == team_id)]
    
    save_game_state()
    return jsonify({'success': True, 'message': 'Kayıt silindi!'})

@app.route('/api/add-manual-player', methods=['POST'])
def add_manual_player():
    data = request.get_json() or {}
    player_id = int(data.get('player_id', 1))
    isim = data.get('isim')
    mevki = data.get('mevki', 'CF')
    reyting = data.get('reyting', '85')
    res_url = data.get('res_url', '')
    coins = int(data.get('coins', 5000))

    if not isim:
        return jsonify({'success': False, 'error': 'Oyuncu adı boş olamaz!'}), 400

    new_player = {
        'isim': isim,
        'mevki': mevki.upper(),
        'reyting': str(reyting),
        'res_url': res_url,
        'resim_url': res_url,
        'kaynak_paket': 'Manuel Ekleme',
        'coins': coins,
        'on_market': False
    }

    target_squad = game_state['p1_squad'] if player_id == 1 else game_state['p2_squad']
    
    if any(p.get('isim') == isim for p in target_squad):
        return jsonify({'success': False, 'error': 'Bu isimde oyuncu zaten kadroda var!'}), 400

    target_squad.append(new_player)
    save_game_state()
    return jsonify({'success': True, 'message': 'Manuel oyuncu kadroya eklendi!'})

def deduct_coins_if_possible(player_id, cost):
    coin_key = 'p1_coins' if player_id == 1 else 'p2_coins'
    if game_state[coin_key] < cost:
        return False
    game_state[coin_key] -= cost
    save_game_state()
    return True

@app.route('/api/open-pack', methods=['POST'])
def open_pack():
    data = request.get_json() or {}
    mode = data.get('mode')
    val = data.get('value')
    player_id = int(data.get('player_id', 1))

    cost = 0
    if mode == 'random':
        cost = 200
    elif mode == 'position':
        cost = 300
    elif mode == 'specific_position':
        cost = 400
    elif mode == 'selected':
        cost = 200

    if cost > 0:
        if not deduct_coins_if_possible(player_id, cost):
            return jsonify({'error': f'Yeterli coinsiniz yok! Bu işlem {cost} coins gerektirir.'}), 400

    if not futbolcular_data:
        return jsonify({'error': 'Veri bulunamadı'}), 400

    pack_players = []
    pack_name = ""

    if mode == 'random':
        valid_packs = {pack: players for pack, players in futbolcular_data.items() if len(players) >= 4}
        if val and val != 'Tümü':
            valid_packs = {pack: players for pack, players in valid_packs.items() if extract_year(pack) == val}
        if not valid_packs:
            return jsonify({'error': 'Uygun paket bulunamadı!'}), 400
        pack_name = random.choice(list(valid_packs.keys()))
        pack_players = [dict(p, kaynak_paket=pack_name) for p in futbolcular_data[pack_name]]

    elif mode == 'selected':
        if not val or val not in futbolcular_data:
            return jsonify({'error': 'Geçersiz paket!'}), 400
        pack_name = val
        pack_players = [dict(p, kaynak_paket=pack_name) for p in futbolcular_data[val]]

    elif mode == 'position':
        if not val or val not in POSITION_GROUPS:
            return jsonify({'error': 'Geçersiz kategori!'}), 400
        target_pos = POSITION_GROUPS[val]
        
        matching = []
        for p_name, players_list in futbolcular_data.items():
            for p in players_list:
                if p.get('mevki', '').upper() in target_pos:
                    p_copy = p.copy()
                    p_copy['kaynak_paket'] = p_name
                    matching.append(p_copy)

        if not matching:
            return jsonify({'error': 'Bu kategoride oyuncu yok!'}), 400
        pack_name = f"{val} Özel 15'li Paketi"
        pack_players = random.sample(matching, min(15, len(matching)))

    elif mode == 'specific_position':
        if not val:
            return jsonify({'error': 'Geçersiz mevki!'}), 400
        target_m = val.upper()
        
        matching = []
        for p_name, players_list in futbolcular_data.items():
            for p in players_list:
                if p.get('mevki', '').upper() == target_m:
                    p_copy = p.copy()
                    p_copy['kaynak_paket'] = p_name
                    matching.append(p_copy)

        if not matching:
            return jsonify({'error': f'{target_m} mevkisinde oyuncu bulunamadı!'}), 400
        pack_name = f"Spesifik {target_m} 15'li Paketi"
        pack_players = random.sample(matching, min(15, len(matching)))

    for p in pack_players:
        if 'coins' not in p:
            p['coins'] = 1000

    return jsonify({'pack_name': pack_name, 'players': pack_players})

@app.route('/api/get-random-market-players', methods=['GET'])
def get_random_market_players():
    if not futbolcular_data:
        return jsonify({'error': 'Veri bulunamadı'}), 400
    
    all_flat_players = []
    for pack_name, players_list in futbolcular_data.items():
        for p in players_list:
            p_copy = p.copy()
            p_copy['kaynak_paket'] = pack_name
            all_flat_players.append(p_copy)
            
    if not all_flat_players:
        return jsonify({'error': 'Oyuncu bulunamadı'}), 400
        
    random_two = random.sample(all_flat_players, min(2, len(all_flat_players)))
    return jsonify(random_two)

@app.route('/api/add-batch-to-market', methods=['POST'])
def add_batch_to_market():
    data = request.get_json() or {}
    items = data.get('items', [])

    added_count = 0
    for item in items:
        player = item.get('player')
        price = int(item.get('price', 1000))
        if player and player.get('isim'):
            already = any(m['player'].get('isim') == player.get('isim') for m in game_state['market'])
            if not already:
                player['on_market'] = True
                game_state['market'].append({
                    'player': player,
                    'price': price,
                    'seller_id': 'system'
                })
                added_count += 1

    save_game_state()
    return jsonify({'success': True, 'message': f'{added_count} oyuncu başarıyla transfer pazarı vitrinine eklendi!'})

def generate_special_pack(data_pool, pack_type, tier):
    filtered = []
    for p in data_pool:
        try:
            r = int(p.get('reyting', 0))
        except:
            r = 0
            
        if tier == '82-83' and 82 <= r <= 83:
            filtered.append(p)
        elif tier == '84-85' and 84 <= r <= 85:
            filtered.append(p)
        elif tier == 'high':
            max_r = 90 if pack_type == 'big-time' else 89
            if 86 <= r <= max_r:
                filtered.append(p)

    if not filtered:
        filtered = data_pool

    selected_players = []

    if tier in ['82-83', '84-85']:
        selected_players = random.choices(filtered, k=10)
    else:
        pool_87 = [p for p in filtered if str(p.get('reyting')) == '87']
        pool_88 = [p for p in filtered if str(p.get('reyting')) == '88']
        
        weights_pool = []
        for p in filtered:
            r_val = int(p.get('reyting', 86))
            if r_val == 86:
                weights_pool.extend([p] * 5)
            else:
                weights_pool.append(p)

        p87 = random.choice(pool_87) if pool_87 else (random.choice(filtered) if filtered else {})
        p88 = random.choice(pool_88) if pool_88 else (random.choice(filtered) if filtered else {})
        
        selected_players = [p87, p88]
        while len(selected_players) < 10:
            selected_players.append(random.choice(weights_pool))
        
        random.shuffle(selected_players)

    tier_name = '86-90' if (pack_type == 'big-time' and tier == 'high') else ('86-89' if tier == 'high' else tier)
    pack_name_str = f"{'Big Time' if pack_type == 'big-time' else 'Epic'} Paketi ({tier_name})"
    
    result = []
    for p in selected_players:
        p_copy = dict(p, kaynak_paket=pack_name_str)
        if 'coins' not in p_copy: p_copy['coins'] = 5000
        result.append(p_copy)
        
    return pack_name_str, result

@app.route('/api/open-epic-tier', methods=['POST'])
def open_epic_tier():
    data = request.get_json() or {}
    tier = data.get('tier', '82-83')
    player_id = int(data.get('player_id', 1))

    cost = 250 if tier == '82-83' else (350 if tier == '84-85' else 500)
    if not deduct_coins_if_possible(player_id, cost):
        return jsonify({'error': f'Yeterli coinsiniz yok! Bu paket {cost} coins gerektirir.'}), 400

    if not epic_data:
        return jsonify({'error': 'Epic veri seti bulunamadı!'}), 400
    pack_name, pack_players = generate_special_pack(epic_data, 'epic', tier)
    return jsonify({'pack_name': pack_name, 'players': pack_players})

@app.route('/api/open-big-time-tier', methods=['POST'])
def open_big_time_tier():
    data = request.get_json() or {}
    tier = data.get('tier', '82-83')
    player_id = int(data.get('player_id', 1))

    cost = 250 if tier == '82-83' else (350 if tier == '84-85' else 500)
    if not deduct_coins_if_possible(player_id, cost):
        return jsonify({'error': f'Yeterli coinsiniz yok! Bu paket {cost} coins gerektirir.'}), 400

    if not big_time_data:
        return jsonify({'error': 'Big Time veri seti bulunamadı!'}), 400
    pack_name, pack_players = generate_special_pack(big_time_data, 'big-time', tier)
    return jsonify({'pack_name': pack_name, 'players': pack_players})

def generate_guaranteed_agent_pool(data_pool, agent_name):
    if not data_pool:
        return agent_name, []

    pool_86 = [p for p in data_pool if str(p.get('reyting')) == '86']
    pool_87 = [p for p in data_pool if str(p.get('reyting')) == '87']

    p86 = random.choice(pool_86) if pool_86 else random.choice(data_pool)
    p87 = random.choice(pool_87) if pool_87 else random.choice(data_pool)

    weighted_pool = []
    for p in data_pool:
        try:
            r = int(p.get('reyting', 82))
        except:
            r = 82
            
        if r <= 84:
            weight = (86 - r) ** 4 * 10
        else:
            weight = max(1, int(105 - r) ** 2)
            
        weighted_pool.extend([p] * int(weight))

    remaining_players = random.choices(weighted_pool, k=8)
    
    selected_players = [p86, p87] + remaining_players
    random.shuffle(selected_players)
    
    result = []
    for p in selected_players:
        p_copy = dict(p, kaynak_paket=agent_name)
        if 'coins' not in p_copy: p_copy['coins'] = 5000
        result.append(p_copy)
        
    return agent_name, result

@app.route('/api/open-epic-all', methods=['POST'])
def open_epic_all():
    data = request.get_json() or {}
    player_id = int(data.get('player_id', 1))
    cost = 400
    if not deduct_coins_if_possible(player_id, cost):
        return jsonify({'error': f'Yeterli coinsiniz yok! Bu agent {cost} coins gerektirir.'}), 400

    if not epic_data:
        return jsonify({'error': 'Epic veri seti bulunamadı!'}), 400
    pack_name, pack_players = generate_guaranteed_agent_pool(epic_data, 'Epic Özel Agent')
    return jsonify({'pack_name': pack_name, 'players': pack_players})

@app.route('/api/open-big-time-all', methods=['POST'])
def open_big_time_all():
    data = request.get_json() or {}
    player_id = int(data.get('player_id', 1))
    cost = 400
    if not deduct_coins_if_possible(player_id, cost):
        return jsonify({'error': f'Yeterli coinsiniz yok! Bu agent {cost} coins gerektirir.'}), 400

    if not big_time_data:
        return jsonify({'error': 'Big Time veri seti bulunamadı!'}), 400
    pack_name, pack_players = generate_guaranteed_agent_pool(big_time_data, 'Big Time Özel Agent')
    return jsonify({'pack_name': pack_name, 'players': pack_players})

@app.route('/api/get-pack-names', methods=['GET'])
def get_pack_names():
    return jsonify(CACHED_PACK_NAMES)

@app.route('/api/get-pack-players', methods=['POST'])
def get_pack_players():
    data = request.get_json() or {}
    pack_name = data.get('pack_name')
    if not pack_name or pack_name not in futbolcular_data:
        return jsonify({'error': 'Paket bulunamadı'}), 400
    
    players_copy = [dict(p, kaynak_paket=pack_name) for p in futbolcular_data[pack_name]]
    return jsonify(players_copy)

@app.route('/api/add-to-squad', methods=['POST'])
def add_to_squad():
    data = request.get_json() or {}
    player = data.get('player')
    player_id = data.get('player_id')

    if not player:
        return jsonify({'error': 'Oyuncu bulunamadı'}), 400

    target_squad = game_state['p1_squad'] if player_id == 1 else game_state['p2_squad']

    if not any(p.get('isim') == player.get('isim') for p in target_squad):
        player_copy = player.copy()
        player_copy['on_market'] = False
        target_squad.append(player_copy)
        save_game_state()
        return jsonify({'success': True, 'message': f'Oyuncu kadroya eklendi!'})
    
    return jsonify({'success': False, 'message': 'Bu oyuncu zaten kadroda var!'})

@app.route('/api/update-player-coins', methods=['POST'])
def update_player_coins():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    new_coins = int(data.get('coins', 1000))
    player_id = data.get('player_id')

    squad = game_state['p1_squad'] if player_id == 1 else game_state['p2_squad']
    
    found = False
    for p in squad:
        if p.get('isim') == player_name:
            p['coins'] = new_coins
            found = True
            for item in game_state['market']:
                if item['seller_id'] == player_id and item['player'].get('isim') == player_name:
                    item['price'] = new_coins
            break

    if found:
        save_game_state()
        return jsonify({'success': True, 'message': 'Oyuncu coins değeri güncellendi!'})
    return jsonify({'success': False, 'error': 'Oyuncu kadroda bulunamadı!'}), 400

@app.route('/api/sell-player', methods=['POST'])
def sell_player():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    seller_id = data.get('player_id')

    seller_squad = game_state['p1_squad'] if seller_id == 1 else game_state['p2_squad']
    
    player_to_sell = None
    for p in seller_squad:
        if p.get('isim') == player_name:
            player_to_sell = p
            break

    if not player_to_sell:
        return jsonify({'error': 'Oyuncu kadronuzda bulunamadı!'}), 400

    already_on_market = any(item['seller_id'] == seller_id and item['player'].get('isim') == player_name for item in game_state['market'])

    if not already_on_market:
        player_to_sell['on_market'] = True
        price = player_to_sell.get('coins', 1000)
        game_state['market'].append({
            'player': player_to_sell,
            'price': price,
            'seller_id': seller_id
        })
        save_game_state()
        return jsonify({'success': True, 'message': 'Oyuncu transfer pazarına eklendi!'})
    else:
        return jsonify({'success': True, 'message': 'Oyuncu zaten pazarda satışta!'})

@app.route('/api/remove-from-squad', methods=['POST'])
def remove_from_squad():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    player_id = data.get('player_id')

    squad = game_state['p1_squad'] if player_id == 1 else game_state['p2_squad']
    
    player_to_remove = None
    for p in squad:
        if p.get('isim') == player_name:
            player_to_remove = p
            break

    if player_to_remove:
        squad.remove(player_to_remove)
        game_state['market'] = [item for item in game_state['market'] if not (item['seller_id'] == player_id and item['player'].get('isim') == player_name)]
        save_game_state()
        return jsonify({'success': True, 'message': 'Oyuncu kadrodan ve pazardan silindi!'})

    return jsonify({'success': False, 'error': 'Oyuncu bulunamadı!'}), 400

@app.route('/api/remove-from-market', methods=['POST'])
def remove_from_market():
    data = request.get_json() or {}
    player_name = data.get('player_name')

    market_item = None
    for item in game_state['market']:
        if item['player'].get('isim') == player_name:
            market_item = item
            break

    if market_item:
        game_state['market'].remove(market_item)
        if market_item['seller_id'] == 'system':
            save_game_state()
            return jsonify({'success': True, 'message': 'Sistem ilanı pazardan kaldırıldı!'})
        
        actual_seller = market_item['seller_id']
        squad = game_state['p1_squad'] if actual_seller == 1 else game_state['p2_squad']
        for p in squad:
            if p.get('isim') == player_name:
                p['on_market'] = False
                break
        save_game_state()
        return jsonify({'success': True, 'message': 'Oyuncu pazardan kaldırıldı!'})

    return jsonify({'success': False, 'error': 'İlan bulunamadı!'}), 400

@app.route('/api/buy-player', methods=['POST'])
def buy_player():
    data = request.get_json() or {}
    player_name = data.get('player_name')
    buyer_id = data.get('player_id')

    market_item = None
    for item in game_state['market']:
        if item['player'].get('isim') == player_name:
            market_item = item
            break

    if not market_item:
        return jsonify({'success': False, 'error': 'Bu oyuncu artık pazarda yok!'}), 400

    seller_id = market_item['seller_id']
    price = market_item['price']

    if seller_id != 'system' and buyer_id == seller_id:
        return jsonify({'success': False, 'error': 'Kendi koyduğun oyuncuyu satın alamazsın!'}), 400

    buyer_coins_key = 'p1_coins' if buyer_id == 1 else 'p2_coins'
    buyer_squad_key = 'p1_squad' if buyer_id == 1 else 'p2_squad'

    if game_state[buyer_coins_key] < price:
        return jsonify({'success': False, 'error': 'Yeterli coinsiniz yok!'}), 400

    game_state[buyer_coins_key] -= price
    
    if seller_id != 'system':
        seller_coins_key = 'p1_coins' if seller_id == 1 else 'p2_coins'
        seller_squad_key = 'p1_squad' if seller_id == 1 else 'p2_squad'
        game_state[seller_coins_key] += price

        sold_player = None
        for p in game_state[seller_squad_key]:
            if p.get('isim') == player_name:
                sold_player = p
                break

        if sold_player:
            game_state[seller_squad_key].remove(sold_player)
            sold_player['on_market'] = False
            game_state[buyer_squad_key].append(sold_player)
    else:
        sold_player = market_item['player']
        sold_player['on_market'] = False
        game_state[buyer_squad_key].append(sold_player)

    game_state['market'].remove(market_item)
    save_game_state()
    return jsonify({'success': True, 'message': 'Oyuncu başarıyla satın alındı ve kadronuza eklendi!'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5547))
    app.run(host='0.0.0.0', port=port)