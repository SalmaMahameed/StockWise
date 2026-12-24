/* Registration and login are verified on the server, never in browser storage. */
'use strict';
const registering = location.pathname === '/register';
const get = id => document.getElementById(id);
let csrf = '';
const form = get('access-form'), submit = get('submit-access');
function message(text, success=false) {
  const box=get('form-message');box.textContent=text;box.classList.toggle('success',success);box.hidden=false;box.focus();
}
function setReady() { submit.disabled=false;submit.textContent=registering?'Create account':'Sign in'; }
async function loadCsrf() {
  const response=await fetch('/api/auth/csrf',{cache:'no-store',credentials:'same-origin'});
  if(!response.ok)throw new Error('Unable to prepare the form. Refresh this page.');
  csrf=(await response.json()).csrf_token;
}
if(registering) {
  document.title='Create account · StockWise';
  get('form-kicker').textContent='GET STARTED';
  get('form-title').textContent='Create your account';
  get('form-subtitle').textContent='Register to access the shared StockWise project workspace.';
  for(const id of ['name-field','confirm-field','password-hint'])get(id).hidden=false;
  for(const id of ['name','confirm-password']){get(id).disabled=false;get(id).required=true;}
  get('password').minLength=15;get('password').autocomplete='new-password';
  get('password').setAttribute('aria-describedby','password-hint');
  get('switch-label').textContent='Already have an account?';
  get('switch-link').textContent='Sign in';get('switch-link').href='/login';
  form.action='/api/auth/register';
} else if(new URLSearchParams(location.search).get('registered')==='1') {
  message('Account created. Sign in with your email and password.',true);
}
get('show-password').addEventListener('click',()=>{
  const show=get('password').type==='password';
  get('password').type=show?'text':'password';
  get('confirm-password').type=show?'text':'password';
  get('show-password').textContent=show?'Hide password':'Show password';
  get('show-password').setAttribute('aria-pressed',String(show));
});
form.addEventListener('submit',async event=>{
  event.preventDefault();
  if(!form.reportValidity())return;
  if(registering&&get('password').value!==get('confirm-password').value){message('The passwords do not match.');return;}
  submit.disabled=true;submit.textContent=registering?'Creating account…':'Signing in…';
  get('form-message').hidden=true;
  try {
    const body={email:get('email').value,password:get('password').value};
    if(registering){body.name=get('name').value;body.confirm_password=get('confirm-password').value;}
    const response=await fetch(form.getAttribute('action'),{method:'POST',credentials:'same-origin',cache:'no-store',
      headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)});
    const payload=await response.json();
    if(!response.ok){if(response.status===403)await loadCsrf();throw new Error(payload.error||'Unable to complete this request.');}
    get('password').value='';get('confirm-password').value='';
    location.replace(registering?'/login?registered=1':'/');
  }catch(error){message(error.message||'The server is unavailable. Check the VS Code terminal.');setReady();}
});
loadCsrf().then(setReady).catch(error=>message(error.message));
