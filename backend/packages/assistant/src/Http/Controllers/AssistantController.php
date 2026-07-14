<?php

namespace Propcalc\Assistant\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Routing\Controller;
use Illuminate\Support\Facades\Http;

class AssistantController extends Controller
{
    public function interpret(Request $request)
    {
        return $this->ask($request, "You are a real estate investment analyst. Based on this property "
            ."case (inputs and computed metrics as JSON), give a concise interpretation (max 8 sentences, "
            ."plain English): is this a good deal, what's the main strength, what's the main risk. Data:\n");
    }

    public function dueDiligence(Request $request)
    {
        return $this->ask($request, "Du bist ein Immobilien-Investmentberater. Erstelle auf Deutsch eine "
            ."prägnante Stichpunkt-Checkliste mit Due-Diligence-Fragen, die ein Käufer vor dem Kauf dieser "
            ."Immobilie an Verkäufer, Hausverwaltung oder Makler stellen sollte, basierend auf folgenden "
            ."Objektdaten (JSON):\n");
    }

    private function ask(Request $request, string $instruction)
    {
        $data = $request->validate([
            'inputs' => 'required|array',
            'results' => 'required|array',
        ]);

        $response = Http::withHeaders([
            'x-api-key' => config('assistant.api_key'),
            'anthropic-version' => '2023-06-01',
            'content-type' => 'application/json',
        ])->post('https://api.anthropic.com/v1/messages', [
            'model' => config('assistant.model'),
            'max_tokens' => 700,
            'messages' => [['role' => 'user', 'content' => $instruction.json_encode($data)]],
        ]);

        if ($response->failed()) {
            return response()->json(['error' => $response->json('error.message', 'Assistant request failed')], 502);
        }

        return response()->json(['text' => $response->json('content.0.text')]);
    }
}
