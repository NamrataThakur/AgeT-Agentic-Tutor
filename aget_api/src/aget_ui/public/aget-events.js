//This JS file does two things:
// 1. Connect to FastAPI SSE Endpoint
// 2. Displays a message "Job Completed" and sends the event to chainlit through window.postMessage()
 
(function () {

    let eventSource = null;


    // ============================================================
    // Configuration
    // ============================================================

    const FASTAPI_URL = "http://localhost:8000";


    // ============================================================
    // Show browser notification
    // ============================================================

    function showNotification(message) {

        const existing =
            document.getElementById(
                "aget-job-notification"
            );

        if (existing) {
            existing.remove();
        }


        const notification =
            document.createElement("div");


        notification.id =
            "aget-job-notification";


        notification.innerText =
            message;


        notification.style.position =
            "fixed";

        notification.style.bottom =
            "20px";

        notification.style.right =
            "20px";

        notification.style.padding =
            "12px 18px";

        notification.style.borderRadius =
            "8px";

        notification.style.zIndex =
            "99999";

        notification.style.background =
            "#1f2937";

        notification.style.color =
            "white";


        document.body.appendChild(
            notification
        );


        setTimeout(
            function () {

                notification.remove();

            },
            5000
        );
    }


    // ============================================================
    // Connect to FastAPI SSE
    // ============================================================

    function connectSSE(interviewId) {

        if (!interviewId) {

            console.error(
                "SSE: interview_id is missing."
            );

            return;
        }


        console.log(
            "Connecting SSE:",
            interviewId
        );


        // Close previous connection
        if (eventSource) {

            eventSource.close();

            eventSource = null;
        }


        const url =
            `${FASTAPI_URL}/events/${encodeURIComponent(interviewId)}`;


        eventSource =
            new EventSource(url);

        
        // ========================================================
        // JOB STARTED
        // ========================================================

        eventSource.addEventListener(
            "job.started",
            function (event) {

                console.log(
                    "SSE job.started:",
                    event.data
                );


                const data =
                    JSON.parse(event.data);


                // ------------------------------------------------
                // 1. Browser displays notification
                // ------------------------------------------------

                showNotification(
                    "Background job started."
                );


                // ------------------------------------------------
                // 2. Browser → Chainlit
                // ------------------------------------------------
                //
                // Chainlit frontend receives this window message
                // and forwards it to @cl.on_window_message.
                //

                window.postMessage(
                    {
                        type:
                            "aget-job-started",

                        data:
                            data
                    },

                    window.location.origin
                );
            }
        );


        // ========================================================
        // JOB COMPLETED
        // ========================================================

        eventSource.addEventListener(
            "job.completed",
            function (event) {

                console.log(
                    "SSE job.completed:",
                    event.data
                );


                const data =
                    JSON.parse(event.data);


                // ------------------------------------------------
                // 1. Browser displays notification
                // ------------------------------------------------

                showNotification(
                    "Background job completed."
                );


                // ------------------------------------------------
                // 2. Browser → Chainlit
                // ------------------------------------------------
                //
                // Chainlit frontend receives this window message
                // and forwards it to @cl.on_window_message.
                //

                window.postMessage(
                    {
                        type:
                            "aget-job-completed",

                        data:
                            data
                    },

                    window.location.origin
                );
            }
        );


        // ========================================================
        // JOB FAILED
        // ========================================================

        eventSource.addEventListener(
            "job.failed",
            function (event) {

                console.log(
                    "SSE job.failed:",
                    event.data
                );


                const data =
                    JSON.parse(event.data);


                showNotification(
                    "Background job failed."
                );


                // Browser → Chainlit

                window.postMessage(
                    {
                        type:
                            "aget-job-failed",

                        data:
                            data
                    },

                    window.location.origin
                );
            }
        );


        // ========================================================
        // SSE ERROR
        // ========================================================

        eventSource.onerror =
            function (error) {

                console.error(
                    "SSE connection error:",
                    error
                );
            };
    }


    // ============================================================
    // Receive SSE connection instruction
    // ============================================================
    //
    // Chainlit sends this message when the background job starts.
    //
    // Chainlit -> browser:
    //
    // {
    //     type: "aget-connect-sse",
    //     interview_id: "..."
    // }
    //
    // ============================================================

    window.addEventListener(
        "message",
        function (event) {

            const message =
                event.data;


            if (!message) {
                return;
            }


            if (
                message.type ===
                "aget-connect-sse"
            ) {

                console.log(
                    "Received SSE connection request:",
                    message.interview_id
                );


                connectSSE(
                    message.interview_id
                );
            }
        }
    );

})();