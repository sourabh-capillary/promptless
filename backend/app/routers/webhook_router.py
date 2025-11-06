from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import JSONResponse
import logging
from datetime import datetime
from typing import Dict, Any

from app.models.webhook_models import (
    GitHubWebhookPayload, 
    JiraWebhookPayload, 
    WebhookResponse,
    WebhookEventType
)
from app.services.doc_intelligence_service import DocumentIntelligenceService
from app.models.doc_models import DocIntelligenceConfig
from app.services.redis_service import redis_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/github", response_model=WebhookResponse)
async def handle_github_webhook(
    request: Request,
    payload: GitHubWebhookPayload
):
    """
    Handle GitHub webhook events (PR opened, merged, updated)
    """
    try:
        logger.info(f"Received GitHub webhook: {payload.action}")
        
        # Analyze the PR for documentation impact
        if payload.pull_request:
            pr_title = payload.pull_request.title
            pr_body = payload.pull_request.body or ""
            change_summary = f"{pr_title}\n\n{pr_body}"
            
            # Initialize document intelligence service
            config = DocIntelligenceConfig()
            doc_service = DocumentIntelligenceService(redis_service, config)
            
            # Analyze change impact
            try:
                analysis = await doc_service.analyze_change_impact(change_summary, "github")
                logger.info(f"Found {len(analysis.affected_docs)} affected documents for PR #{payload.pull_request.number}")
                
                # TODO: Store analysis results for frontend review
                # TODO: Send notifications if high priority
                
            except Exception as e:
                logger.error(f"Error analyzing PR impact: {str(e)}")
        
        # For now, just return success
        return WebhookResponse(
            success=True,
            message=f"GitHub webhook processed successfully for PR #{payload.pull_request.number if payload.pull_request else 'unknown'}",
            event_type=WebhookEventType.GITHUB_PR_MERGED if payload.action == "closed" and payload.pull_request and payload.pull_request.merged else None,
            processed_at=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error processing GitHub webhook: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing webhook: {str(e)}")

@router.post("/jira", response_model=WebhookResponse)
async def handle_jira_webhook(
    request: Request
):
    """
    Handle JIRA webhook events (issue created, updated, resolved)
    """
    try:
        # Get raw request body for debugging
        raw_body = await request.body()
        raw_body_str = raw_body.decode('utf-8')
        
        # Log to console and file
        logger.info(f"Raw JIRA webhook body: {raw_body_str}")
        
        # Try to parse as JSON
        import json
        try:
            json_payload = json.loads(raw_body)
            logger.info(f"Parsed JIRA webhook JSON: {json_payload}")
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {str(e)}")
            raise HTTPException(status_code=400, detail="Invalid JSON payload")
        
        # Try to validate against our model
        try:
            payload = JiraWebhookPayload(**json_payload)
            logger.info(f"Successfully validated JIRA webhook: {payload.webhookEvent}")
            logger.info(f"summary: {payload.issue.fields.get('summary') if payload.issue.fields else 'N/A'}")
            logger.info(f"description: {payload.issue.fields.get('description') if payload.issue.fields else 'N/A'}")
            logger.info(f"status: {payload.issue.fields.get('status') if payload.issue.fields else 'N/A'}")
            logger.info(f"assignee: {payload.issue.fields.get('assignee') if payload.issue.fields else 'N/A'}")
            logger.info(f"reporter: {payload.issue.fields.get('reporter') if payload.issue.fields else 'N/A'}")
        except Exception as validation_error:
            logger.error(f"Validation error: {str(validation_error)}")
            logger.error(f"Expected fields: {list(JiraWebhookPayload.__fields__.keys())}")
            logger.error(f"Received payload keys: {list(json_payload.keys())}")
            
            # Try to provide more specific error information
            error_details = []
            if isinstance(validation_error, ValueError):
                error_details.append(f"Value error: {str(validation_error)}")
            elif hasattr(validation_error, 'errors'):
                for error in validation_error.errors():
                    field = error.get('loc', ['unknown'])[-1]
                    msg = error.get('msg', 'validation error')
                    error_details.append(f"Field '{field}': {msg}")
            
            error_message = f"Validation error: {str(validation_error)}"
            if error_details:
                error_message += f" Details: {'; '.join(error_details)}"
                
            raise HTTPException(status_code=422, detail=error_message)
        
        # Analyze the webhook payload
        # analysis = analysis_service.analyze_jira_webhook(payload)
        analysis = None
        
        # Log that we received the webhook (analysis will be implemented later)
        logger.info("Analysis service not implemented yet, but webhook received successfully")
        
        # TODO: Here we would:
        # 1. Find relevant documentation using semantic search
        # 2. Generate documentation update suggestions
        # 3. Store the analysis for the frontend to review
        # 4. Send notifications if needed
        
        # For now, just return success with detailed info
        issue_key = "unknown"
        if payload.issue:
            issue_key = payload.issue.key
        elif payload.issue and payload.issue.fields:
            issue_key = payload.issue.fields.get('key', 'unknown')
        
        # Log successful processing
        success_message = f"JIRA webhook processed successfully for issue {issue_key}"
        logger.info(success_message)
            
        return WebhookResponse(
            success=True,
            message=success_message,
            event_type=WebhookEventType.JIRA_ISSUE_UPDATED if "updated" in payload.webhookEvent else None,
            processed_at=datetime.now()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing JIRA webhook: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing webhook: {str(e)}")


