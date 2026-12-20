document.addEventListener('DOMContentLoaded', function() {
    const input = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const chatContainer = document.getElementById('chat-container');
    const testBtn = document.getElementById('test-connection');
    const testStatus = document.getElementById('test-status');

    function addMessage(text, type, sender) {
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message ' + type;
        msgDiv.innerHTML = '<span class="sender">' + sender + '</span><p>' + text + '</p>';
        chatContainer.appendChild(msgDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    async function sendMessage() {
        const text = input.value.trim();
        if (!text) return;

        addMessage(text, 'user', 'USER');
        input.value = '';
        
        const loadingMsg = document.createElement('div');
        loadingMsg.className = 'message system';
        loadingMsg.id = 'loading-indicator';
        loadingMsg.innerHTML = '<p>Waiting for backend response...</p>';
        chatContainer.appendChild(loadingMsg);
        chatContainer.scrollTop = chatContainer.scrollHeight;

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 30000); 

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text }),
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            const indicator = document.getElementById('loading-indicator');
            if (indicator) indicator.remove();
            
            if (!response.ok) throw new Error('HTTP error! status: ' + response.status);
            
            const data = await response.json();
            addMessage(data.response || 'Task completed.', 'system', 'ORCHESTRATOR');
        } catch (error) {
            clearTimeout(timeoutId);
            const indicator = document.getElementById('loading-indicator');
            if (indicator) indicator.remove();
            
            if (error.name === 'AbortError') {
                addMessage('Error: Backend timeout. The server took too long to respond.', 'system', 'SYSTEM');
            } else {
                addMessage('Error: ' + error.message, 'system', 'SYSTEM');
            }
        }
    }

    sendBtn.addEventListener('click', sendMessage);
    input.addEventListener('keypress', function(e) { 
        if (e.key === 'Enter') sendMessage(); 
    });

    testBtn.addEventListener('click', async function() {
        testStatus.textContent = 'Testing...';
        try {
            const res = await fetch('/health');
            if (res.ok) {
                testStatus.textContent = 'Success: Backend is responsive.';
                testStatus.style.color = '#22c55e';
            } else {
                throw new Error('Bad response');
            }
        } catch (e) {
            testStatus.textContent = 'Failed: Backend is unreachable.';
            testStatus.style.color = '#ef4444';
        }
    });
});
