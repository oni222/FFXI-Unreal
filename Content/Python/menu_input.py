"""Cursor navigation shared by paginated character panels."""

def page_cursor(index,count,key,*,arrows=False):
    if not count: return 0
    index=min(index,count-1)
    if key=='Home': return 0
    if key=='End': return count-1
    if key in ('Up','Down'): return (index+(1 if key=='Down' else -1))%count
    if arrows and key in ('Left','Right'): key='PageUp' if key=='Left' else 'PageDown'
    if key not in ('PageUp','PageDown'): return index
    page=(index//10+(1 if key=='PageDown' else -1))%((count+9)//10)
    return min(page*10+index%10,count-1)

def clicked_row(key,index,count,*,paged=True):
    """Discard stale clicks instead of wrapping them to a different action."""
    suffix=key[3:]
    if suffix.isdecimal():
        row=int(suffix)
        choice=(index//10*10 if paged else 0)+row
        if (not paged or row<10) and choice<count:
            return choice,'Enter'
    return index,''
