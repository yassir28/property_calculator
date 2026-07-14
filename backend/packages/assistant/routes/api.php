<?php

use Illuminate\Support\Facades\Route;
use Propcalc\Assistant\Http\Controllers\AssistantController;

Route::post('/assistant/interpret', [AssistantController::class, 'interpret']);
Route::post('/assistant/due-diligence', [AssistantController::class, 'dueDiligence']);
