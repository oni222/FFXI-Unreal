"""The market uses server-issued quote IDs and server inventory slots."""
import unreal as u
from menu_input import clicked_row,page_cursor

def read_market(folder,player):
    rows=(folder/'rill-market.tsv').read_text().splitlines()
    if len(rows)<2 or rows[0]!=str(player.id) or rows[-1]!='END':
        raise ValueError('Market updating')
    quotes=[tuple(map(int,line.split())) for line in rows[1:-1]]
    if any(len(row)!=6 for row in quotes): raise ValueError('Incomplete quote')
    return quotes

def submit(menu,city,op,value):
    city.talk.seq+=1
    menu.pending=city.talk.seq
    menu.until=city.clock+5
    u.log(f'RillTalk {menu.pending} 17719296 {op} {value}')

def price(menu,city,pc,player,click):
    if not click: return True
    slot,expected=menu.pricing
    menu.switch('Bazaar',pc)
    menu.shopping=False
    if click[0]=='say' and len(click)>1:
        value=click[1].strip()
        item=player.inventory.get(slot) if player else None
        if not item or item.id!=expected:
            menu.notice='Item changed.'
        elif not value.isascii() or not value.isdecimal() or len(value)>7:
            menu.notice='Enter 0 to 9999999 gil.'
        else:
            submit(menu,city,18,int(value)*100+slot)
            return True
        menu.until=city.clock+3
    return True

def totals(cost,qty,rate):
    subtotal=cost*qty
    tax=subtotal*rate//10000
    return subtotal,tax,subtotal+tax

def show(menu,city,pc,p,key):
    if menu.confirm and key in ('Left','Right','Up','Down'):
        menu.amount=max(1,min(menu.confirm[0][2],menu.amount+(1 if key in ('Right','Up') else -1)))
        key=''
    if key in ('Left','Right'):
        menu.shopping=not menu.shopping
        menu.index=0
        menu.confirm=None
    name=city.talk.item
    try: quotes=read_market(menu.peer.folder,p)
    except (ValueError,OSError):
        # Quotes are replaced while the map thread is publishing a frame.
        # Never process a confirmation against a partial snapshot.
        if not menu.view:
            panel=('Bazaar','Bazaar',[],-1,[],'','select','Waiting for current listings...',[],[],[],-1)
            u.RillLogin.character_panel(*panel)
            menu.view=panel
        return True
    rows=[]
    if menu.shopping:
        for side,slot,ident,item,qty,cost in quotes:
            if side: rows.append((name(str(item)),item,qty,cost,ident))
        title=menu.peer.name or 'Bazaar'
        helptext='Select an item to purchase. Left or Right opens your own bazaar.'
    else:
        listed={slot:cost for side,slot,_,_,_,cost in quotes if not side}
        for slot,it in p.inventory.items():
            if slot and p.worn(it) is None:
                rows.append((name(str(it.id)),it.id,it.count,listed.get(slot,0),slot))
        title='My Bazaar'
        helptext='Enter sets a unit price. Left or Right browses the nearby seller.'
    if key.startswith('cmd'):
        menu.index,key=clicked_row(key,menu.index,len(rows))
    menu.index=page_cursor(menu.index,len(rows),key)
    info=[title,f'{p.gil:,} gil']
    if rows:
        row=rows[menu.index]
        label,item,qty,cost,ident=row
        info.extend([label,f'Quantity   {qty}',f'{cost:,} gil each' if cost else 'Not for sale'])
        if menu.shopping:
            rate=getattr(menu.peer,'tax',0)
            if menu.confirm and menu.confirm!=(row,rate):
                menu.confirm=None
                key=''
            if not menu.confirm: menu.amount=qty
            subtotal,tax,total=totals(cost,menu.amount,rate)
            info.extend([f'Buy   {menu.amount} / {qty}',f'Subtotal   {subtotal:,}',f'Tax ({rate/100:g}%)   {tax:,}',f'Total   {total:,} gil'])
            if key=='Enter':
                if menu.confirm:
                    submit(menu,city,17,ident*1000+menu.amount)
                    menu.confirm=None
                else: menu.confirm=(row,rate)
            if menu.confirm: helptext=f'Buy {menu.amount} for {total:,} gil? Arrows change quantity. Enter confirms. Q cancels.'
        elif key=='Enter':
            menu.pricing=ident,item
            menu.switch('Set Price',pc)
            u.RillLogin.say_input(str(cost),'Gil per item   /   0 removes the listing')
            return True
    else:
        info.append('No items for sale.' if menu.peer.can_trade or not menu.shopping else 'Move within 6 m of a seller.')
        menu.confirm=None
    first=menu.index//10*10
    if menu.pending: helptext='Waiting for server...'
    elif city.clock<menu.until: helptext=menu.notice
    panel=(title,'Bazaar',[r[0] for r in rows[first:first+10]],menu.index-first,info,'','select',helptext,[r[1] for r in rows[first:first+10]],[],[],-1)
    if panel!=menu.view:
        u.RillLogin.character_panel(*panel)
        menu.view=panel
    return True
