import requests
import json
import os
from flask import Flask, render_template_string, request, redirect, url_for, flash, session, make_response

# Inicializamos la aplicación Flask
app = Flask(__name__)
app.secret_key = os.urandom(24) 

# URLs de la API de HubSpot
API_BASE_URL = "https://api.hubapi.com/automation/v4/flows"
API_ACCOUNT_INFO_URL = "https://api.hubapi.com/account-info/v3/details"

# --- LÓGICA DE LA API (Adaptada para la web) ---

def get_api_headers():
    """Construye las cabeceras para la API usando el token guardado en la sesión."""
    access_token = session.get('hubspot_token')
    if not access_token:
        return None
    return {
        'accept': "application/json",
        'content-type': "application/json",
        'authorization': f"Bearer {access_token}"
    }

# --- RUTAS DE LA APLICACIÓN WEB ---

@app.route('/')
def index():
    """Paso 1: Pantalla de selección de acción (Exportar o Importar)."""
    # Si el usuario ya está logueado, lo mandamos al dashboard
    if 'hubspot_token' in session:
        return redirect(url_for('dashboard'))
    return render_template_string(HTML_TEMPLATE, step='action_selection')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Paso 2: Pantalla para ingresar el Access Token."""
    if request.method == 'POST':
        token = request.form['token']
        session['hubspot_token'] = token
        
        # Verificamos el token y obtenemos info de la cuenta
        headers = get_api_headers()
        try:
            response = requests.get(API_ACCOUNT_INFO_URL, headers=headers)
            response.raise_for_status()
            account_data = response.json()
            session['account_name'] = account_data.get('accountName', 'Nombre no disponible')
            session['portal_id'] = account_data.get('portalId', 'ID no disponible')
            flash(f"Conectado exitosamente a la cuenta: {session['account_name']}", 'success')
            return redirect(url_for('dashboard'))
        except requests.exceptions.RequestException as e:
            session.clear() # Limpiamos la sesión si el token es inválido
            flash(f'Token inválido o error de conexión: {e}', 'danger')
            return redirect(url_for('login', action=request.args.get('action')))
            
    # Guardamos la acción elegida (exportar o importar)
    action = request.args.get('action')
    if action:
        session['action'] = action
    return render_template_string(HTML_TEMPLATE, step='token_input')


@app.route('/dashboard')
def dashboard():
    """Paso 3: Pantalla principal de trabajo (Exportar o Importar)."""
    if 'hubspot_token' not in session:
        return redirect(url_for('index'))

    workflows = []
    # Si la acción es exportar, obtenemos la lista de workflows
    if session.get('action') == 'export':
        headers = get_api_headers()
        try:
            response = requests.get(API_BASE_URL, headers=headers)
            response.raise_for_status()
            workflows = response.json().get('results', [])
        except requests.exceptions.RequestException as e:
            flash(f'Error al obtener workflows: {e}.', 'danger')

    return render_template_string(HTML_TEMPLATE, step='dashboard', workflows=workflows)

@app.route('/export/<flow_id>')
def export_workflow(flow_id):
    """Lógica para exportar un workflow específico."""
    headers = get_api_headers()
    if not headers:
        return redirect(url_for('index'))

    url = f"{API_BASE_URL}/{flow_id}"
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        workflow_data = response.json()
        
        download_response = make_response(json.dumps(workflow_data, indent=2, ensure_ascii=False))
        download_response.headers['Content-Disposition'] = f'attachment; filename=workflow_export_{flow_id}.json'
        download_response.headers['Content-Type'] = 'application/json'
        
        return download_response
    except requests.exceptions.RequestException as e:
        flash(f'Error al exportar: {e}', 'danger')
        return redirect(url_for('dashboard'))

@app.route('/import', methods=['POST'])
def import_workflow():
    """Lógica para importar un workflow desde un archivo."""
    headers = get_api_headers()
    if not headers:
        return redirect(url_for('index'))

    if 'json_file' not in request.files or not request.files['json_file'].filename:
        flash('No se seleccionó ningún archivo.', 'warning')
        return redirect(url_for('dashboard'))

    file = request.files['json_file']

    if file and file.filename.endswith('.json'):
        try:
            payload = json.load(file.stream)
            keys_to_remove = ['id', 'uuid', 'createdAt', 'updatedAt', 'revisionId', 'flowId', 'nextAvailableActionId', 'crmObjectCreationStatus']
            for key in keys_to_remove: payload.pop(key, None)
            payload['isEnabled'] = False

            response = requests.post(API_BASE_URL, headers=headers, data=json.dumps(payload))
            response.raise_for_status()
            new_workflow = response.json()
            flash(f"¡Workflow importado con éxito! Nuevo ID: {new_workflow.get('id')}", 'success')
        except Exception as e:
            flash(f'Error durante la importación: {e}', 'danger')
    else:
        flash('Por favor, selecciona un archivo .json válido.', 'warning')
    
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    """Limpia la sesión y redirige al inicio."""
    session.clear()
    flash('Has cerrado la sesión.', 'info')
    return redirect(url_for('index'))


# --- PLANTILLA HTML (Reestructurada para el nuevo flujo) ---

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gestor de Workflows de HubSpot</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css">
    <style>
        body { background-color: #f0f2f5; font-family: sans-serif; }
        .action-card {
            border: 1px solid #d1d9e2;
            border-radius: 1rem;
            text-decoration: none;
            color: #33475b;
            transition: all 0.2s ease-in-out;
        }
        .action-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 8px 25px rgba(0,0,0,0.1);
            border-color: #7c98b6;
        }
        .action-card i { font-size: 3rem; color: #ff7a59; }
        .header-info { border-bottom: 1px solid #e0e0e0; padding-bottom: 1rem; margin-bottom: 1rem; }
    </style>
</head>
<body>
    <div class="container mt-5 mb-5">
        
        <div class="text-center mb-5">
             <img src="https://www.hubspot.com/hubfs/HubSpot_Logos/HSLogo_color.svg" alt="HubSpot Logo" height="40">
             <h3> + </h3>
             <img src="https://f.hubspotusercontent00.net/hubfs/7716657/Logo-Progresus-2-1.png" alt="progresus logo" height="40">
        </div>

        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }} alert-dismissible fade show" role="alert">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}

        {% if step == 'action_selection' %}
            <div class="text-center">
                <h1 class="mb-3">¿Qué deseas hacer?</h1>
                <p class="text-muted">Selecciona una opción para comenzar.</p>
            </div>
            <div class="row mt-5">
                <div class="col-md-6 mb-3">
                    <a href="{{ url_for('login', action='export') }}" class="action-card d-block p-5 text-center">
                        <i class="bi bi-box-arrow-down"></i>
                        <h3 class="mt-3">Exportar Workflows</h3>
                        <p class="text-muted">Ver la lista de tus workflows y guardarlos como un archivo JSON.</p>
                    </a>
                </div>
                <div class="col-md-6 mb-3">
                    <a href="{{ url_for('login', action='import') }}" class="action-card d-block p-5 text-center">
                        <i class="bi bi-box-arrow-in-up"></i>
                        <h3 class="mt-3">Importar Workflow</h3>
                        <p class="text-muted">Crear un nuevo workflow en tu cuenta a partir de un archivo JSON.</p>
                    </a>
                </div>
            </div>
        {% endif %}
        
        {% if step == 'token_input' %}
             <div class="row justify-content-center">
                <div class="col-md-6">
                    <div class="card shadow-sm border-0">
                         <div class="card-body p-4">
                            <h4 class="card-title text-center">Conectar con HubSpot</h4>
                            <p class="text-muted text-center">Ingresa tu Access Token para continuar con la acción de <strong>{{ 'exportar' if session.action == 'export' else 'importar' }}</strong>.</p>
                            <form action="{{ url_for('login') }}" method="POST">
                                <div class="mb-3">
                                    <input type="password" class="form-control" name="token" placeholder="Tu Access Token de HubSpot" required>
                                </div>
                                <div class="d-grid">
                                    <button type="submit" class="btn btn-primary">Verificar y Conectar</button>
                                </div>
                            </form>
                         </div>
                    </div>
                </div>
             </div>
        {% endif %}

        {% if step == 'dashboard' %}
            <div class="header-info d-flex justify-content-between align-items-center">
                <div>
                    <small class="text-muted">Conectado a:</small>
                    <h5 class="mb-0">{{ session.account_name }} <span class="badge bg-secondary">ID: {{ session.portal_id }}</span></h5>
                </div>
                <a href="{{ url_for('logout') }}" class="btn btn-outline-secondary btn-sm">Cambiar de Cuenta</a>
            </div>

            {% if session.action == 'export' %}
                <div class="card shadow-sm border-0">
                     <div class="card-header bg-white"><h5>Tus Workflows</h5></div>
                     <div class="card-body">
                        {% if workflows %}
                            <table class="table table-hover">
                                <thead><tr><th>Nombre</th><th>ID</th><th class="text-end">Acción</th></tr></thead>
                                <tbody>
                                    {% for wf in workflows %}
                                    <tr>
                                        <td>{{ wf.name }}</td>
                                        <td><code>{{ wf.id }}</code></td>
                                        <td class="text-end">
                                            <a href="/export/{{ wf.id }}" class="btn btn-sm btn-success">Exportar JSON</a>
                                        </td>
                                    </tr>
                                    {% endfor %}
                                </tbody>
                            </table>
                        {% else %}
                            <p>No se encontraron workflows.</p>
                        {% endif %}
                     </div>
                </div>
            {% endif %}

            {% if session.action == 'import' %}
                <div class="card shadow-sm border-0">
                    <div class="card-header bg-white"><h5>Importar Workflow</h5></div>
                    <div class="card-body">
                        <p class="text-muted">Selecciona un archivo <code>.json</code> para crear un nuevo workflow.</p>
                        <form action="/import" method="POST" enctype="multipart/form-data">
                            <div class="input-group">
                                <input type="file" class="form-control" name="json_file" accept=".json" required>
                                <button type="submit" class="btn btn-info">Subir e Importar</button>
                            </div>
                        </form>
                    </div>
                </div>
            {% endif %}
        {% endif %}
        
        <footer class="text-center text-muted mt-5">
            <small>Creado por El Jhon</small>
        </footer>
    </div>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""

# --- Ejecución de la Aplicación ---
if __name__ == '__main__':
    app.run(debug=True, port=5000)