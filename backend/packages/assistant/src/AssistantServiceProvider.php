<?php

namespace Propcalc\Assistant;

use Illuminate\Support\Facades\Route;
use Illuminate\Support\ServiceProvider;

class AssistantServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->mergeConfigFrom(__DIR__.'/../config/assistant.php', 'assistant');
    }

    public function boot(): void
    {
        Route::prefix('api')->middleware('api')->group(__DIR__.'/../routes/api.php');
    }
}
