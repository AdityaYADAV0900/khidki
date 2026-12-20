# Day-1 verification commands (record REAL outputs in ai/evidence/day1_verification.md)
Replace `$P` with profile `khidki`, `$R` with the region Dev1 chose (ap-south-1 primary). Do not paste credentials anywhere.
```
aws sts get-caller-identity --profile $P
# 1. Polly: is a Hindi voice available (engine + region)?
aws polly describe-voices --language-code hi-IN --region $R --profile $P --query "Voices[].[Id,Gender,SupportedEngines]" --output table
aws polly describe-voices --language-code hi-IN --region us-east-1 --profile $P --query "Voices[].[Id,SupportedEngines]" --output table
aws polly synthesize-speech --output-format mp3 --voice-id <ID_FROM_ABOVE> --engine neural --language-code hi-IN --region $R --profile $P --text "नमस्ते, यह एक परीक्षण है" test_hi.mp3
# 2. Transcribe: hi-IN batch job on a short wav you recorded (synthetic content only)
aws s3 cp sample_hi.wav s3://$AUDIO_BUCKET/test/sample_hi.wav --profile $P
aws transcribe start-transcription-job --transcription-job-name khidki-day1-$(date +%s) --language-code hi-IN --media MediaFileUri=s3://$AUDIO_BUCKET/test/sample_hi.wav --output-bucket-name $AUDIO_BUCKET --region $R --profile $P
aws transcribe list-transcription-jobs --max-results 3 --region $R --profile $P
# 3. Bedrock: which text models can this account call in this region?
aws bedrock list-foundation-models --by-output-modality TEXT --region $R --profile $P --query "modelSummaries[].[modelId,providerName]" --output table
aws bedrock list-inference-profiles --region $R --profile $P
# minimal call (use a model id Dev1 confirms is enabled; Hindi quality unknown until you test):
aws bedrock-runtime converse --model-id $BEDROCK_MODEL_ID --messages '[{"role":"user","content":[{"text":"अंगीठी कमरे में जल रही है। JSON में बताओ।"}]}]' --region $R --profile $P
```
Record for each: command, date, region, result (ok/AccessDenied/not available), voice id, latency. **Do not guess:** if a service/voice/model is unavailable, write "NOT AVAILABLE in <region> on <date>" and tell Dev1 the same hour. Decision table: Bedrock unavailable -> PARSER_BACKEND=mock for demo (disclose); Polly hi-IN missing in region -> cross-region client; Transcribe hi-IN failing -> demo uses pre-recorded transcripts + Polly only, labelled. Pricing: look up current AWS pricing pages and record URL+date; do not estimate from memory.
