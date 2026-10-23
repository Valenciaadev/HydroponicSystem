<?php
// Explicit test process only: auth SQLite :memory:, marker-owned Core fixture.
declare(strict_types=1);

use App\Models\User;
use Illuminate\Contracts\Console\Kernel as ConsoleKernel;
use Illuminate\Contracts\Http\Kernel as HttpKernel;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

function respond(array $value): void
{
    echo json_encode($value, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES)."\n";
    flush();
}

try {
    $stage = 'parameters';
    $web = getenv('HYDROBOX_TEST_WEB_ROOT');
    $port = getenv('HYDROBOX_TEST_DB_PORT');
    $marker = getenv('HYDROBOX_TEST_MARKER');
    if (getenv('APP_ENV') !== 'testing' || ! $web || ! $port || ! ctype_digit($port)
        || (int) $port < 1024 || (int) $port > 65535 || (int) $port === 3306
        || ! preg_match('/^[a-f0-9-]{36}$/D', (string) $marker)) {
        throw new RuntimeException('Explicit disposable fixture required.');
    }
    $stage = 'bootstrap';
    require $web.'/vendor/autoload.php';
    $app = require $web.'/bootstrap/app.php';
    $app->loadEnvironmentFrom('.env.testing.example');
    $app->make(ConsoleKernel::class)->bootstrap();
    config()->set([
        'database.default' => 'sqlite', 'database.connections.sqlite' => [
            'driver' => 'sqlite', 'url' => null, 'database' => ':memory:',
            'prefix' => '', 'foreign_key_constraints' => true,
        ],
        'database.connections.fixture' => [
            'driver' => 'mysql', 'host' => '127.0.0.1', 'port' => (int) $port,
            'database' => 'hydrobox', 'username' => 'root', 'password' => '',
            'charset' => 'utf8mb4', 'collation' => 'utf8mb4_unicode_ci', 'strict' => true,
        ],
        'hydrobox.core_connection' => 'fixture', 'hydrobox.core_site_key' => 'university-lab',
        'cache.default' => 'array', 'session.driver' => 'array', 'mail.default' => 'array',
        'hashing.bcrypt.rounds' => 4, 'hydrobox_mqtt_v1.enabled' => false,
        'hydrobox.camera' => [
            'enabled' => true, 'relay_base_url' => getenv('HYDROBOX_TEST_ORIGIN'),
            'signing_key' => 'synthetic-only-camera-signing-key-for-disposable-tests',
            'session_ttl_seconds' => 300, 'publish_grant_ttl_seconds' => 60,
            'max_sessions_per_user' => 3,
        ],
    ]);
    $stage = 'ownership';
    DB::purge('sqlite');
    $core = DB::connection('fixture');
    if ($core->table('desktop_fixture_guard')->value('marker') !== $marker
        || (int) $core->table('schema_versions')->max('version_number') !== 7) {
        throw new RuntimeException('Fixture ownership/schema mismatch.');
    }
    foreach ([
        '0001_01_01_000000_create_users_table.php',
        '2025_11_03_193540_add_role_to_users_table.php',
        '2025_11_07_052525_add_estado_to_users_table.php',
        '2025_11_20_213216_create_personal_access_tokens_table.php',
        '2026_09_06_000000_create_api_site_memberships_table.php',
        '2026_09_06_000001_create_api_idempotency_records_table.php',
        '2026_09_06_000002_create_api_edge_principals_table.php',
        '2026_09_15_000000_create_api_refresh_tokens_table.php',
        '2026_09_26_000000_create_api_camera_sessions_table.php',
        '2026_10_21_000000_add_personal_profile_to_users_table.php',
        '2026_10_22_000000_create_api_account_creations_table.php',
        '2026_10_23_000000_add_auth_family_to_api_camera_sessions.php',
    ] as $file) {
        $stage = $file;
        (require $web.'/database/migrations/'.$file)->up();
    }
    $stage = 'seed';
    foreach (['admin' => 'admin', 'operator' => 'usuario'] as $name => $role) {
        $user = User::create(['name' => 'Synthetic '.$name, 'email' => $name.'@example.test',
            'password' => 'synthetic-only-password', 'role' => $role, 'estado' => 'Activo']);
        DB::table('api_site_memberships')->insert(['user_id' => $user->id,
            'site_key' => 'university-lab', 'is_active' => true]);
    }
    if (! $core->table('crop_cycles')->where('is_active', 1)->exists()) {
        $core->table('crop_cycles')->insert(['cycle_uuid' => 'aabbccdd-0000-4000-8000-aabbccddeeff',
            'crop_id' => $core->table('crops')->where('crop_key', 'lettuce')->value('crop_id'),
            'started_at' => now(), 'is_active' => 1]);
    }
    $stage = 'requests';
    $kernel = $app->make(HttpKernel::class);
    respond(['ok' => true]);
    while (($line = fgets(STDIN)) !== false) {
        $message = json_decode($line, true, flags: JSON_THROW_ON_ERROR);
        if (($message['operation'] ?? '') === 'shutdown') {
            respond(['ok' => true]);
            break;
        }
        if (($message['operation'] ?? '') === 'snapshot') {
            respond(['ok' => true, 'commands' => $core->table('actuator_commands')->get([
                'command_uuid', 'status_key', 'target_state'])->all(),
                'grants' => DB::table('api_camera_sessions')->get(['session_uuid', 'status_key'])->all()]);
            continue;
        }
        app('auth')->forgetGuards(); // A long-lived fixture must not retain the previous bearer.
        $server = ['HTTPS' => 'on', 'HTTP_HOST' => $message['host'], 'SERVER_PORT' => '443'];
        foreach ($message['headers'] as $name => $value) {
            $key = strtoupper(str_replace('-', '_', $name));
            $server[in_array($key, ['CONTENT_TYPE', 'CONTENT_LENGTH'], true) ? $key : 'HTTP_'.$key] = $value;
        }
        $request = Request::create($message['path'], $message['method'], [], [], [], $server,
            base64_decode($message['body'], true));
        $response = $kernel->handle($request);
        respond(['ok' => true, 'status' => $response->getStatusCode(),
            'headers' => $response->headers->all(), 'body' => base64_encode((string) $response->getContent())]);
        $kernel->terminate($request, $response);
    }
} catch (Throwable $error) {
    respond(['ok' => false, 'error_type' => $error::class, 'stage' => $stage,
        'source' => basename($error->getFile()).':'.$error->getLine()]); // No SQL/password dumps.
    exit(1);
}
