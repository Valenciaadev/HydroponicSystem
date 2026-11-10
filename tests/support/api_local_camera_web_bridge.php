<?php
// Explicit disposable cross-language fixture. No Core DB, .env or real key.
declare(strict_types=1);

use App\Models\User;
use App\Services\Auth\HumanTokenService;
use App\Services\Camera\LocalCameraGrantService;
use Illuminate\Contracts\Console\Kernel;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use App\Http\Responses\ApiV1Response;
use Laravel\Sanctum\PersonalAccessToken;

function reply(array $data): void
{
    echo json_encode($data, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES)."\n";
    flush();
}

try {
    if (getenv('HYDROBOX_NATIVE_CAMERA_WEB_INTEGRATION') !== '1' || getenv('APP_ENV') !== 'testing') {
        throw new RuntimeException('Explicit disposable fixture required');
    }
    $temporary = realpath(dirname((string) getenv('APP_CONFIG_CACHE')));
    if ($temporary === false || $temporary !== getcwd()
        || ! str_starts_with(basename($temporary), 'hb-native-laravel-')
        || getenv('DB_CONNECTION') !== 'sqlite' || getenv('DB_DATABASE') !== ':memory:'
        || getenv('APP_KEY') !== 'base64:'.base64_encode('0123456789abcdef0123456789abcdef')) {
        throw new RuntimeException('Disposable paths and synthetic key required');
    }
    foreach (['CONFIG', 'ROUTES', 'SERVICES', 'PACKAGES', 'EVENTS'] as $cache) {
        $path = (string) getenv('APP_'.$cache.'_CACHE');
        if (realpath(dirname($path)) !== $temporary || basename($path) !== strtolower($cache).'.php'
            || file_exists($path)) {
            throw new RuntimeException('Fresh disposable cache files required');
        }
    }
    $web = $argv[1];
    require $web.'/vendor/autoload.php';
    $app = require $web.'/bootstrap/app.php';
    if (DIRECTORY_SEPARATOR === '\\') {
        // Laravel's default absolute cache prefixes omit Windows drive letters.
        // Point only this disposable process at its caller-owned temp files.
        $app->addAbsoluteCachePathPrefix(substr((string) getenv('APP_CONFIG_CACHE'), 0, 3));
    }
    $app->useStoragePath((string) getenv('LARAVEL_STORAGE_PATH'));
    // Never load a user's .env or cached configuration. The caller points
    // APP_*_CACHE and storage at its own temporary directory before bootstrap.
    $app->loadEnvironmentFrom('.env.hydrobox-native-test-does-not-exist');
    $app->make(Kernel::class)->bootstrap();
    config()->set([
        'database.default' => 'sqlite', 'database.connections.sqlite' => [
            'driver' => 'sqlite', 'url' => null, 'database' => ':memory:',
            'prefix' => '', 'foreign_key_constraints' => true,
        ],
        'cache.default' => 'array', 'session.driver' => 'array', 'mail.default' => 'array',
        'logging.default' => 'null', 'hashing.bcrypt.rounds' => 4,
        'hydrobox.core_site_key' => 'university-lab', 'hydrobox.core_device_key' => 'edge_main',
        'hydrobox.camera.local_enabled' => true, 'hydrobox.camera.enabled' => false,
        'hydrobox.camera.session_ttl_seconds' => 300,
    ]);
    DB::purge('sqlite');
    foreach ([
        '0001_01_01_000000_create_users_table.php',
        '2025_11_03_193540_add_role_to_users_table.php',
        '2025_11_07_052525_add_estado_to_users_table.php',
        '2025_11_20_213216_create_personal_access_tokens_table.php',
        '2026_09_06_000000_create_api_site_memberships_table.php',
        '2026_09_15_000000_create_api_refresh_tokens_table.php',
        '2026_09_26_000000_create_api_camera_sessions_table.php',
        '2026_10_21_000000_add_personal_profile_to_users_table.php',
        '2026_10_23_000000_add_auth_family_to_api_camera_sessions.php',
    ] as $file) {
        (require $web.'/database/migrations/'.$file)->up();
    }
    $user = User::create(['name' => 'Synthetic Native Camera', 'email' => 'native@example.invalid',
        'password' => 'synthetic-test-password-only', 'role' => 'usuario', 'estado' => 'Activo']);
    $user->forceFill(['api_uuid' => 'a538ff9a-6e15-4c3b-bd23-81d5476ee02f'])->save();
    DB::table('api_site_memberships')->insert(['user_id' => $user->id,
        'site_key' => 'university-lab', 'is_active' => true]);
    $pairs = [];
    reply(['ready' => true]);
    while (($line = fgets(STDIN)) !== false) {
        $message = json_decode($line, true, flags: JSON_THROW_ON_ERROR);
        $service = app(LocalCameraGrantService::class);
        try {
            if ($message['op'] === 'login') {
                $pair = app(HumanTokenService::class)->issue($user, 'synthetic-native');
                $pairs[] = $pair;
                $user->withAccessToken(PersonalAccessToken::findToken($pair['access_token']));
                reply(['ok' => true, 'pair' => $pair]);
            } elseif ($message['op'] === 'identity') {
                reply(['ok' => true, 'principal' => [
                    'principal_uuid' => $user->api_uuid, 'principal_type' => 'user',
                    'name' => $user->name, 'email' => $user->email, 'role_key' => 'operator',
                    'status_key' => 'active', 'site_keys' => ['university-lab'],
                    'scopes' => ['profile:read', 'camera:read'],
                ]]);
            } elseif ($message['op'] === 'issue') {
                $user->withAccessToken(PersonalAccessToken::findToken($pairs[$message['login']]['access_token']));
                reply(['ok' => true, 'proof' => $service->issue($user, 'university-lab', 'edge_main', $message['challenge'])]);
            } elseif ($message['op'] === 'verify') {
                $data = $service->verify('university-lab', 'edge_main', $message['challenge'], $message['grant']);
                $request = Request::create('/api/v1/sites/university-lab/camera-local/verify');
                reply(['ok' => true, 'envelope' => ApiV1Response::success($request, $data)->getData(true)]);
            } elseif ($message['op'] === 'logout') {
                $user->withAccessToken(PersonalAccessToken::findToken($pairs[$message['login']]['access_token']));
                app(HumanTokenService::class)->revokeCurrentFamily($user);
                reply(['ok' => true]);
            } else {
                throw new RuntimeException('Unsupported fixture operation');
            }
        } catch (App\Exceptions\ApiV1Exception $error) {
            reply(['ok' => false, 'denied' => true]); // Never print a proof or exception context.
        }
    }
} catch (Throwable $error) {
    reply(['ok' => false, 'error_type' => $error::class,
        'source' => basename($error->getFile()).':'.$error->getLine()]);
    exit(1);
}
