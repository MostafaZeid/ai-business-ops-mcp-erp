<?php

namespace App\Providers;

use Illuminate\Support\Facades\Http;
use Illuminate\Support\ServiceProvider;

/**
 * Laravel ServiceProvider bridging Krayin CRM Quotes & Leads to the Python FastMCP ERP Sidecar.
 */
class KrayinMcpBridgeServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->singleton('krayin.mcp.bridge', function () {
            return Http::baseUrl((string) config('services.ops_mcp_sidecar.url', 'http://127.0.0.1:8012'))
                ->acceptJson()
                ->timeout(30);
        });
    }
}
