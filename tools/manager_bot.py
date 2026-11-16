"""Owner-only Telegram operations console; audit covers this manager's actions."""
import asyncio
import html
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite
from telegram import InlineKeyboardButton as Button, InlineKeyboardMarkup as Markup
from telegram.ext import CommandHandler, CallbackQueryHandler, MessageHandler, filters

STARTED = time.time()


def audit(actor, action, service='', result='ok'):
    suite.STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    path=suite.STATE/'manager-audit.sqlite'
    fd=os.open(path,os.O_CREAT|os.O_WRONLY,0o600);os.close(fd)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS events (timestamp REAL, actor INTEGER, action TEXT, service TEXT, result TEXT)')
        db.execute('INSERT INTO events VALUES (?,?,?,?,?)',(time.time(),actor,action,service,result))


def owner_id():
    values=suite.credentials()
    return int(values.get('manager',{}).get('OWNER_ID') or values.get('vibecoder',{}).get('OWNER_ID') or 0)


def authorized(update):
    actor=update.effective_user.id if update.effective_user else 0
    allowed=bool(owner_id() and actor==owner_id() and update.effective_chat and update.effective_chat.type=='private')
    if not allowed:audit(actor,'access_denied',result='denied')
    return allowed


def redact(text):
    for values in suite.credentials().values():
        for key,value in values.items():
            if isinstance(value,str) and len(value)>=4 and any(word in key.upper() for word in ('TOKEN','KEY','HASH','PASS','SECRET','SESSION')):
                text=text.replace(value,'[REDACTED]')
    text=re.sub(r'\b\d{8,12}:[A-Za-z0-9_-]{25,}','[REDACTED]',text)
    text=re.sub(r'\b(?:gh[pousr]_|github_pat_|sk-|AIza)[A-Za-z0-9_-]{16,}','[REDACTED]',text)
    text=re.sub(r'(?im)((?:password|secret|api[_-]?key|authorization|session_string|access_token)\s*[=:]\s*)[^\r\n]+',r'\1[REDACTED]',text)
    text=re.sub(r'(?i)(https?://)[^/\s:@]+:[^/\s@]+@',r'\1[REDACTED]@',text)
    return text


def service_status(name):
    disabled_file=suite.STATE/'disabled.json'
    disabled=json.loads(disabled_file.read_text()) if disabled_file.exists() else {}
    if name in disabled:return '⚪ Disabled · credentials need attention'
    if name=='media':return '🐳 Docker stack · use Status for health'
    if not suite.running(name):return '🔴 Stopped'
    pid=json.loads((suite.STATE/f'{name}.pid').read_text())['pid']
    fields=Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()
    elapsed=max(0,float(Path('/proc/uptime').read_text().split()[0])-int(fields[19])/os.sysconf('SC_CLK_TCK'))
    return f'🟢 Running · {int(elapsed)//3600}h {int(elapsed)%3600//60}m'


def menu():
    return Markup([[Button('🖥 Services',callback_data='mgr:services'),Button('📋 Access & actions',callback_data='mgr:audit')],
                   [Button('🔄 Refresh',callback_data='mgr:home'),Button('✖ Cancel input',callback_data='mgr:cancel')]])


async def show(update,text,keyboard=None):
    if update.callback_query:
        await update.callback_query.edit_message_text(text,reply_markup=keyboard or menu(),parse_mode='HTML')
    else:await update.effective_message.reply_text(text,reply_markup=keyboard or menu(),parse_mode='HTML')


async def manager(update,context):
    if not authorized(update):return
    context.user_data.pop('manager_pending',None)
    audit(update.effective_user.id,'open_dashboard')
    await show(update,'<b>Suite Control Center</b>\n\nServices · Credentials · Activity\n'
               f'Manager process uptime: {int(time.time()-STARTED)//60} minutes\n'
               'Access: owner only · private chat\n\n'
               '<i>The audit records manager access/actions, not every visit to your apps. '
               'Logs are redacted on export; local originals remain private.</i>')


async def callback(update,context):
    if not authorized(update):
        await update.callback_query.answer('Access denied',show_alert=True);return
    await update.callback_query.answer()
    actor=update.effective_user.id
    parts=update.callback_query.data.split(':')
    action=parts[1]
    if action=='cancel':
        context.user_data.pop('manager_pending',None)
        await show(update,'Input cancelled.');return
    if action=='home':return await manager(update,context)
    if action=='services':
        keyboard=Markup([[Button(name,callback_data=f'mgr:service:{name}')] for name in suite.SERVICES]+[[Button('‹ Dashboard',callback_data='mgr:home')]])
        await show(update,'<b>Services</b>\nChoose a service to inspect its uptime, logs and credentials.',keyboard);return
    if action=='audit':
        audit(actor,'view_audit')
        with sqlite3.connect(suite.STATE/'manager-audit.sqlite') as db:
            rows=db.execute('SELECT timestamp,actor,action,service,result FROM events ORDER BY rowid DESC LIMIT 20').fetchall()
        text='\n'.join(f'{time.strftime("%m-%d %H:%M UTC",time.gmtime(ts))} · {who} · {event} {name} · {result}' for ts,who,event,name,result in rows)
        await show(update,'<b>Recent manager access & actions</b>\n<pre>'+html.escape(text)+'</pre>');return
    if len(parts)<3 or parts[2] not in suite.SERVICES:return
    name=parts[2]
    if action=='service':
        audit(actor,'view_service',name)
        text=f'<b>{html.escape(name)}</b>\n{service_status(name)}'
        if name=='media':
            proc=await asyncio.create_subprocess_exec('docker','compose','-f',str(suite.media_compose()),'ps','--format','json',stdout=-1,stderr=-1)
            out,_=await asyncio.wait_for(proc.communicate(),15)
            text+='\n<pre>'+html.escape(redact(out.decode())[-2200:])+'</pre>'
        keyboard=Markup([[Button('▶ Start',callback_data=f'mgr:ask-start:{name}'),Button('■ Stop',callback_data=f'mgr:ask-stop:{name}')],
                         [Button('🔐 Credentials',callback_data=f'mgr:keys:{name}'),Button('📄 Logs',callback_data=f'mgr:logs:{name}')],
                         [Button('‹ Services',callback_data='mgr:services')]])
        await show(update,text,keyboard)
    elif action=='keys':
        keys=list(suite.SERVICES[name][4])
        keys += [key for key in suite.credentials().get(name,{}) if key not in keys and any(word in key for word in ('TOKEN','KEY','HASH','PASS'))]
        keys=[key for key in keys if key!='OWNER_ID']
        keyboard=Markup([[Button(key+(' · saved' if suite.credentials().get(name,{}).get(key) else ' · missing'),callback_data=f'mgr:set:{name}:{key}')] for key in keys]+[[Button('‹ Service',callback_data=f'mgr:service:{name}')]])
        await show(update,'<b>Credentials</b>\nValues are never shown. Choose a field to replace it. Owner changes require local configuration.',keyboard)
    elif action=='set':
        key=parts[3] if len(parts)==4 else ''
        allowed=set(suite.SERVICES[name][4])|set(suite.credentials().get(name,{}))
        if key not in allowed or key=='OWNER_ID':return
        context.user_data['manager_pending']=(name,key,time.time()+120)
        await show(update,f'<b>Replace {html.escape(key)}</b>\nSend one text message or a UTF-8 .txt file (up to 16 KB) within 2 minutes. '
                   'The message must be deleted successfully before the new value is saved.\n\n'
                   'Only send this credential in this private chat. Use /cancel to cancel.')
    elif action.startswith('ask-'):
        operation=action[4:]
        if name in ('manager','vibecoder'):
            await show(update,'The control bot cannot stop itself from this menu. Use the Codespace task to restart it safely.');return
        context.user_data['manager_confirm']=(operation,name,time.time()+60)
        await show(update,f'<b>Confirm {operation} {html.escape(name)}?</b>\nThis changes the running service.',
                   Markup([[Button('Confirm',callback_data=f'mgr:do:{name}'),Button('Cancel',callback_data=f'mgr:service:{name}')]]))
    elif action=='do':
        confirm=context.user_data.pop('manager_confirm',None)
        if not confirm or confirm[1]!=name or confirm[2]<time.time():return
        operation=confirm[0]
        if operation not in ('start','stop'):return
        audit(actor,'service_'+operation,name,'requested')
        try:
            await asyncio.to_thread(suite.start if operation=='start' else suite.stop,[name])
            audit(actor,'service_'+operation,name)
            await show(update,f'{html.escape(name)}: {operation} completed.')
        except Exception:
            audit(actor,'service_'+operation,name,'failed')
            await show(update,'Operation failed. Inspect the service log; credentials were not included in this error.')
    elif action=='logs':
        audit(actor,'export_logs',name)
        if name=='media':
            proc=await asyncio.create_subprocess_exec('docker','compose','-f',str(suite.media_compose()),'logs','--no-color','--tail','150',stdout=-1,stderr=-1)
            out,_=await asyncio.wait_for(proc.communicate(),15);raw=out[-64000:].decode(errors='replace')
        else:
            path=suite.STATE/f'{name}.log'
            if path.exists():
                with path.open('rb') as file:
                    file.seek(max(0,path.stat().st_size-64000));raw=file.read().decode(errors='replace')
            else:raw='No log recorded.'
        document=io.BytesIO(redact(raw).encode());document.name=f'{name}-redacted.log'
        await update.effective_message.reply_document(document,caption='Recent log tail · sensitive patterns and known credentials redacted. Review before sharing.')


async def credential_input(update,context):
    pending=context.user_data.get('manager_pending')
    if not authorized(update):return
    message=update.effective_message
    # Delete unexpected credential-like messages too; never echo or log their text.
    if not pending:
        if message.text and re.search(r'\b\d{8,12}:[A-Za-z0-9_-]{25,}',message.text):
            try:await message.delete()
            except Exception:pass
        return
    context.user_data.pop('manager_pending',None)
    name,key,deadline=pending
    actor=update.effective_user.id
    if deadline<time.time():
        try:await message.delete()
        except Exception:pass
        await context.bot.send_message(actor,'Credential input expired. Choose the field again.');return
    value=message.text
    if message.document:
        if message.document.file_size is None or message.document.file_size>16384:
            try:await message.delete()
            except Exception:pass
            await context.bot.send_message(actor,'File too large; nothing saved. Delete the upload manually if still visible.');return
        file=await message.document.get_file()
        data=await file.download_as_bytearray()
        try:value=bytes(data).decode('utf-8')
        except UnicodeError:value=None
    try:await message.delete()
    except Exception:
        audit(actor,'credential_update',name,'message_deletion_failed')
        await context.bot.send_message(actor,'Message deletion failed. Nothing was saved. Delete the message manually.');return
    if not value or len(value)>16384 or '\x00' in value:
        await context.bot.send_message(actor,'Invalid value. Nothing was saved.');return
    value=value.strip()
    try:
        if key in ('BOT_TOKEN','VIBE_BOT_TOKEN','TELEGRAM_BOT_TOKEN'):
            if not re.fullmatch(r'\d{8,12}:[A-Za-z0-9_-]{25,}',value) or not await asyncio.to_thread(suite.verify_token,value):
                raise ValueError('Invalid token')
            for other,values in suite.credentials().items():
                if other!=name and value in [values.get(k) for k in ('BOT_TOKEN','VIBE_BOT_TOKEN','TELEGRAM_BOT_TOKEN')]:raise ValueError('Duplicate token')
        if key in ('TELEGRAM_API','TELEGRAM_API_ID') and (not value.isdecimal() or int(value)<=0):raise ValueError('Invalid ID')
        credentials=suite.credentials();credentials.setdefault(name,{})[key]=value
        suite.private_json(suite.STATE/'credentials.json',credentials)
        disabled=suite.STATE/'disabled.json'
        if key.endswith('TOKEN') and disabled.exists():
            values=json.loads(disabled.read_text());values.pop(name,None);suite.private_json(disabled,values)
        audit(actor,'credential_update',name)
        await context.bot.send_message(actor,'Credential saved. Input message deleted. Apply it by stopping and starting the service. Control-bot token changes apply on its next restart. Local changes are included in encrypted backups; the GitHub Codespaces secret is not automatically updated.')
    except Exception:
        audit(actor,'credential_update',name,'validation_failed')
        await context.bot.send_message(actor,'Credential rejected or could not be verified. Nothing was saved.')


def register(application, group=-100):
    import logging
    from telegram.ext import ApplicationHandlerStop
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    async def guarded_command(update, context):
        await manager(update,context)
        raise ApplicationHandlerStop
    async def guarded_callback(update, context):
        await callback(update,context)
        raise ApplicationHandlerStop
    async def guarded_input(update, context):
        message=update.effective_message
        pending=context.user_data.get('manager_pending')
        looks_sensitive=bool(message and message.text and re.search(r'\b\d{8,12}:[A-Za-z0-9_-]{25,}',message.text))
        if pending or looks_sensitive:
            await credential_input(update,context)
            raise ApplicationHandlerStop
    async def guarded_cancel(update, context):
        if context.user_data.get('manager_pending'):
            await cancel(update,context)
            raise ApplicationHandlerStop
    application.add_handler(CommandHandler('cancel',guarded_cancel),group=group)
    application.add_handler(CommandHandler('manager',guarded_command),group=group)
    application.add_handler(CallbackQueryHandler(guarded_callback,pattern=r'^mgr:'),group=group)
    application.add_handler(MessageHandler((filters.TEXT & ~filters.COMMAND)|filters.Document.ALL,guarded_input),group=group)


async def cancel(update,context):
    if not authorized(update):return
    context.user_data.pop('manager_pending',None)
    await update.effective_message.reply_text('Credential input cancelled.')


def main():
    from telegram.ext import Application
    values=suite.credentials().get('manager',{})
    if not values.get('TELEGRAM_BOT_TOKEN') or not owner_id():raise SystemExit('Configure manager token and OWNER_ID locally first')
    application=Application.builder().token(values['TELEGRAM_BOT_TOKEN']).build()
    register(application)
    application.run_polling()

if __name__=='__main__':main()
