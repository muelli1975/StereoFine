"""Diagnostics embedded only in the Windows test bundle. No production entry point."""
def _ui04_probe(root):
    import ctypes as c
    import json
    from pathlib import Path
    from tkinter import ttk, font
    import tkinter as tk
    user=c.windll.user32
    output=Path('ui04.json')
    data={'frames':[], 'problems':[], 'fields':[], 'buttons':[]}
    def record():
        output.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    def walk(w):
        for x in w.winfo_children():
            if isinstance(x,tk.Toplevel) or not x.winfo_ismapped():continue
            yield x
            yield from walk(x)
    def rect(w):
        return [w.winfo_rootx(),w.winfo_rooty(),w.winfo_width(),w.winfo_height()]
    def measure(f,t):
        return int(root.tk.call('font','measure',f,str(t)))
    def label_width(w):
        return w.winfo_width()-2*int(w.cget('padx') or 0)
    # Re-read physical positions after keyboard navigation or scrolling.
    # Never invoke a control or evaluate commands from the observer.
    request = Path('ui-position.request')
    response = Path('ui-position.json')
    mapped = []
    def on_map(event):
        if isinstance(event.widget, tk.Toplevel):
            mapped.append(str(event.widget))
    def selectors():
        items = {}
        for w in walk(root):
            if not (hasattr(w,'_values') and getattr(w,'_text_label',None)):
                continue
            area = None
            parent = w.master
            while parent is not None:
                if hasattr(parent,'_parent_canvas') and 'scrollableframe' in str(parent).lower():
                    area = rect(parent._parent_canvas)
                    break
                parent = getattr(parent,'master',None)
            x,y,width,height = rect(w)
            def owns(px,py):
                target = root.winfo_containing(px,py)
                return target is w or str(target).startswith(str(w)+'.')
            menu = w._dropdown_menu
            end = menu.index('end')
            labels = [str(menu.entrycget(i,'label')).strip() for i in range(end+1)] if end is not None else []
            items[str(w)] = dict(rect=rect(w), viewport=area, value=w.get(),
                                 enabled=w.cget('state') != 'disabled',
                                 options=[str(v).strip() for v in w.cget('values')], labels=labels,
                                 hit=owns(x+width-10,y+height//2), pointer=owns(*root.winfo_pointerxy()))
        return items
    def positions():
        if request.is_file():
            marker = request.read_text(encoding='ascii')
            request.unlink()
            visible = {}
            for widget in walk(root):
                if not (isinstance(widget,ttk.Button) or hasattr(widget,'role')):
                    continue
                x,y,w,h = rect(widget)
                target = root.winfo_containing(x+w//2,y+h//2)
                hit = target is widget or str(target).startswith(str(widget)+'.')
                visible[str(widget)] = [rect(widget),hit]
            current = dict(marker=marker,buttons=visible,mapped=mapped,selectors=selectors())
            temp = response.with_suffix('.tmp')
            temp.write_text(json.dumps(current),encoding='utf-8')
            temp.replace(response)
        root.after(60,positions)
    root.bind_all('<Map>',on_map,add='+')
    data['live_positions']=True
    root.after(60,positions)
    def audit():
        old=data['frames'][0]['items']
        now=data['frames'][-1]['items']
        data['moved']=[key for key in old.keys()|now.keys() if old.get(key)!=now.get(key)]
        data['tk']=float(root.tk.call('tk','scaling'))
        try:data["ctk"]=root._get_window_scaling()
        except Exception:data["ctk"]=None
        data['title']=root.title()
        hwnd=user.GetAncestor(root.winfo_id(),2)
        data['dpi']=user.GetDpiForWindow(hwnd)
        data['root']=rect(root)
        data['corners'] = []
        for item in walk(root):
            kind = type(item).__name__
            if kind not in ('CTkCheckBox', 'CTkEntry', 'CTkComboBox'):
                continue
            area = item._canvas if kind == 'CTkCheckBox' else item
            radius = item.cget('corner_radius')
            bounds = rect(area)
            data['corners'].append([str(item), kind, bounds, radius])
            if radius != (2 if kind == 'CTkCheckBox' else 0):
                data['problems'].append(['radius', str(item), radius])
            if kind == 'CTkCheckBox' and bounds[2:] != [round(data['dpi']/4)] * 2:
                data['problems'].append(['checkbox size', str(item), bounds])
        if not any(kind == 'CTkCheckBox' for _, kind, _, _ in data['corners']):
            data['problems'].append(['missing checkbox measurements'])
        style=ttk.Style(root)
        # Record effective fonts, including inner CTk labels, before moving focus.
        data['typography'] = []
        for widget in walk(root):
            if not isinstance(widget, (tk.Label, ttk.Label, ttk.Button, ttk.Menubutton,
                                       ttk.Entry, ttk.Treeview, ttk.Checkbutton)):
                continue
            spec = widget.cget('font') if 'font' in widget.keys() else None
            if not spec:
                spec = style.lookup(widget.cget('style') or widget.winfo_class(), 'font') or 'TkDefaultFont'
            face = font.Font(root=root, font=spec)
            text = str(widget.cget('text')) if 'text' in widget.keys() else ''
            data['typography'].append([str(widget), text[:65], rect(widget), str(spec),
                                       face.actual('family'), face.actual('weight'), face.metrics('linespace')])
        choices=[]
        for w in walk(root):
            try:
                cls=type(w).__name__
                if isinstance(w,ttk.Combobox):
                    vals=list(w.cget('values') or [w.get()])
                    f=w.cget('font')
                    arrow=next((i for i in range(w.winfo_width()) if 'arrow' in w.identify(i,w.winfo_height()//2)),w.winfo_width()-18)
                    space=arrow-5
                elif isinstance(w,ttk.Menubutton):
                    vals=[w.cget('text')]
                    f=style.lookup(w.cget('style') or 'TMenubutton','font') or 'TkDefaultFont'
                    space=w.winfo_width()-18
                    menu=w.cget('menu')
                    if menu:
                        need=int(root.tk.call('winfo','reqwidth',menu))
                        data.setdefault('popup_requests',[]).append([str(w),need])
                elif hasattr(w,'_values') and getattr(w,'_text_label',None):
                    lab=w._text_label
                    f=lab.cget('font')
                    vals=list(w.cget('values') or [w.get()])
                    space=label_width(lab)
                    if lab.winfo_pixels(lab.cget('wraplength') or 0)>0:
                        sample=tk.Label(root,font=f,wraplength=lab.cget('wraplength'),padx=0,pady=0,borderwidth=0)
                        for val in vals:
                            sample.configure(text=val)
                            if sample.winfo_reqheight()>lab.winfo_height()+1:
                                data['problems'].append(['wrap',str(w),val,sample.winfo_reqheight(),lab.winfo_height()])
                        sample.destroy()
                        space=None
                else:
                    if isinstance(w,ttk.Button) or hasattr(w,'role'):
                        disabled=w.instate(['disabled']) if isinstance(w,ttk.Button) else w.cget('state')=='disabled'
                        data['buttons'].append([str(w),str(w.cget('text')),rect(w),disabled])
                        if not disabled and w.winfo_rooty()>=root.winfo_rooty() and w.winfo_rooty()+w.winfo_height()<=root.winfo_rooty()+root.winfo_height():
                            choices.append(w)
                    continue
                txt=max(vals,key=lambda v:measure(f,v))
                used=measure(f,txt)
                # An item in a scrolling canvas can be inside the root
                # window but covered by the fixed footer. Keep its width
                # evidence without assigning a click to a different button.
                x,y,width,height=rect(w)
                field=[str(w),cls,txt,used,space,rect(w)]
                if 'ctkscrollableframe' in str(w).lower():
                    hit=root.winfo_containing(x+width-10,y+height//2)
                    visible=hit is w or str(hit).startswith(str(w)+'.')
                    data.setdefault('scroll_targets',[]).append([str(w),visible])
                    if not visible:
                        data.setdefault('covered_fields',[]).append(field)
                    else:
                        data['fields'].append(field)
                else:
                    data['fields'].append(field)
                if space is not None and used>space:
                    data['problems'].append(['width',str(w),txt,used,space])
            except Exception as e:
                data['problems'].append(['inspect',str(w),str(e)])
        data['frames']=[f['rect'] for f in data['frames']]
        record()
        if choices:
            button=choices[0]
            before=rect(button)
            tk.Misc.focus_force(button)
            root.update()
            target=getattr(button,'_canvas',button)
            def state():
                if isinstance(button,ttk.Button):
                    return list(button.state())
                return [button._canvas.itemcget('standard04','outline'),button._canvas.itemcget('standard04','dash')]
            data['probe']=[str(button),state()]
            for seq in ('<Enter>','<Leave>'):
                target.event_generate(seq,x=5,y=5)
                root.update()
                data['probe'].append(state())
                if before!=rect(button):data['problems'].append(['hover movement',str(button)])
            tk.Misc.focus_force(root)
        # Read the active theme in the extracted EXE. Never substitute a test palette.
        def inks(name, option):
            return [str(style.lookup(name, option, state)) for state in
                    ((), ('active',), ('disabled', 'active'))]
        palette = data['control_colors'] = {}
        for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar', 'Dialog.Vertical.TScrollbar'):
            palette[name] = inks(name, 'background')
        palette['arrows'] = {name: inks(name, 'arrowcolor') for name in ('TCombobox', 'TMenubutton')}
        for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
            palette['arrows'][name] = inks(name, 'arrowcolor')
            pressed = [style.lookup(name, key, ('pressed',)) for key in ('arrowcolor', 'background')]
            if (palette['arrows'][name] != ['#c6a95e', '#c6a95e', '#727272'] or
                    palette[name] != ['#555555', '#737373', '#282828'] or
                    pressed != ['#c6a95e', '#808080']):
                data['problems'].append(['scrollbar', name, pressed])
        palette['visible'] = []
        for widget in walk(root):
            kind = type(widget).__name__
            if kind in ('CTkScrollbar', 'CTkSlider'):
                prefix = 'scrollbar' if kind == 'CTkScrollbar' else 'button'
                palette['visible'].append([kind, str(widget.cget(prefix + '_color')),
                                           str(widget.cget(prefix + '_hover_color')), rect(widget)])
            elif kind in ('CTkComboBox', 'CTkOptionMenu'):
                palette['visible'].append([kind, widget._canvas.itemcget('dropdown_arrow', 'fill'),
                                           str(widget.cget('state')), rect(widget)])
            elif isinstance(widget, ttk.Button) and len(str(widget.cget('text'))) == 1:
                role = widget.cget('style') or 'TButton'
                palette['visible'].append(['symbol', str(widget.cget('text')), style.layout(role)[0][0]])
        data['complete']=True
        record()
    def sample():
        try:
            if not root.winfo_viewable() or float(root.attributes('-alpha'))==0:
                root.after(100,sample)
                return
            items={str(w):rect(w) for w in walk(root) if isinstance(w,(ttk.Button,ttk.Combobox,ttk.Menubutton,ttk.Checkbutton)) or hasattr(w,'role') or hasattr(w,'_values')}
            data['frames'].append({'rect':rect(root),'items':items})
            if len(data['frames'])<8:root.after(180,sample)
            else:audit()
        except Exception as e:
            data['error']=repr(e)
            record()
    root.after(80,sample)
